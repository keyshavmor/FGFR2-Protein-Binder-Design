"""Top-level hallucination loop: ties strategies 1 + 2 + early-termination together."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

import torch

from .adapters.base import InverseFoldingOracle, StructurePredictor
from .classifier.features import StepSnapshot, extract_features_at_step
from .classifier.model import EarlyTerminationClassifier
from .contact_weights import ScheduleMode, build_weight_tensor, contact_scale_at
from .io.target import TargetSpec
from .loss.composite import LossWeights, composite_loss, loss_components
from .optim.agd import SimplexAGD
from .optim.pssm import PSSMState
from .optim.schedule import ThreePhaseSchedule
from .reseeding.loop import reseed_pssm_from_structure
from .reseeding.temperature import sample_temperature


@dataclass
class HallucinationConfig:
    binder_length: int
    schedule: ThreePhaseSchedule = field(default_factory=ThreePhaseSchedule)
    loss_weights: LossWeights = field(default_factory=LossWeights)
    contact_schedule: ScheduleMode = "cosine"
    use_inverse_folding_loss: bool = True
    reseed_every: int | None = 20            # None disables reseeding
    classifier_check_step: int = 60
    seed: int = 0
    # RealProtenix is a black-box evaluator, so the last PSSM is not always the
    # best structural candidate. Returning the best metric-scored state is safer
    # for experimental candidate generation.
    return_best_by_metrics: bool = True
    # Per-design symmetry-breaking noise on the initial PSSM. Safe to leave at
    # 0 with real Protenix since its diffusion sampler is already stochastic
    # per seed.
    init_noise: float = 0.02


@dataclass
class TrajectoryRecord:
    design_id: int
    final_pssm: torch.Tensor
    final_sequence: str
    final_loss: float
    final_iptm: float
    final_plddt: float           # mean binder pLDDT, [0, 100]
    final_ipsae: float           # binder<->target ipSAE, [0, 1]
    snapshots: list[StepSnapshot]
    early_terminated: bool


class Hallucinator:
    def __init__(
        self,
        predictor: StructurePredictor,
        oracle: InverseFoldingOracle,
        target: TargetSpec,
        cfg: HallucinationConfig,
        classifier: EarlyTerminationClassifier | None = None,
    ) -> None:
        self.predictor = predictor
        self.oracle = oracle
        self.target = target
        self.cfg = cfg
        self.classifier = classifier
        bmin, bmax = target.binder_length_range
        if not (bmin <= cfg.binder_length <= bmax):
            raise ValueError(
                f"binder_length={cfg.binder_length} is outside target "
                f"{target.name!r} binder_length_range [{bmin}, {bmax}]"
            )
        self.contact_weights = build_weight_tensor(target.contact_weights)

    def run(self, design_id: int = 0) -> TrajectoryRecord:
        # With RealProtenix the structural loss terms are detached; only IF-NLL
        # provides a gradient back to the PSSM. Refuse to run if it's disabled.
        if not self.cfg.use_inverse_folding_loss:
            raise ValueError(
                "use_inverse_folding_loss=False removes the only differentiable "
                "loss term (RealProtenix is a no-grad evaluator). The optimization "
                "would have no gradient signal to drive the binder PSSM."
            )
        rng = random.Random(self.cfg.seed + design_id)
        torch.manual_seed(self.cfg.seed + design_id)

        device = getattr(self.predictor, "device", torch.device("cpu"))
        state = PSSMState.uniform(self.cfg.binder_length).to(device)
        if self.cfg.init_noise > 0:
            with torch.no_grad():
                state.pssm.data.add_(torch.randn_like(state.pssm) * self.cfg.init_noise)
                state.project()
        # Per-design contact-weight tensor on the same device.
        contact_weights_dev = self.contact_weights.to(device)
        opt = SimplexAGD(state, lr=self.cfg.schedule.soft.lr)
        snapshots: list[StepSnapshot] = []
        early_terminated = False

        total_steps = self.cfg.schedule.total_steps
        global_step = 0
        best_score: float | None = None
        best_state: PSSMState | None = None
        best_pred = None
        best_total: torch.Tensor | None = None

        for phase in self.cfg.schedule.phases():
            if phase.sharpening_beta is not None:
                state.sharpen_log(phase.sharpening_beta)
            opt.lr = phase.lr

            for _ in range(phase.n_steps):
                if state.pssm.grad is not None:
                    state.pssm.grad = None

                pred, comps, total = self._evaluate_state(
                    state, contact_weights_dev, global_step, total_steps
                )

                score = self._selection_score(pred, comps)
                if best_score is None or score > best_score:
                    best_score = score
                    best_state = PSSMState(state.pssm.detach().clone()).to(device)
                    best_pred = pred
                    best_total = total.detach().clone()

                if global_step == self.cfg.classifier_check_step and self.classifier is not None:
                    snap = extract_features_at_step(
                        global_step, pred, comps, total, contact_weights_dev
                    )
                    snapshots.append(snap)
                    if self.classifier.should_terminate(snap.features):
                        early_terminated = True
                        if self.cfg.return_best_by_metrics and best_state is not None:
                            assert best_total is not None and best_pred is not None
                            return self._finalize(
                                design_id,
                                best_state,
                                best_total,
                                best_pred,
                                snapshots,
                                early_terminated=True,
                            )
                        return self._finalize(
                            design_id, state, total, pred, snapshots, early_terminated=True
                        )
                else:
                    if global_step % 10 == 0:
                        snap = extract_features_at_step(
                            global_step, pred, comps, total, contact_weights_dev
                        )
                        snapshots.append(snap)

                total.backward()
                opt.step()

                if (
                    self.cfg.reseed_every is not None
                    and global_step > 0
                    and global_step % self.cfg.reseed_every == 0
                    and phase.name == "soft"           # only reseed during soft phase
                ):
                    T = sample_temperature(rng)
                    state = reseed_pssm_from_structure(pred, self.oracle, T).to(device)
                    opt = SimplexAGD(state, lr=opt.lr)

                global_step += 1

        # Final eval (no grad).
        final_pred, final_comps, final_total = self._evaluate_state(
            state, contact_weights_dev, total_steps - 1, total_steps
        )
        final_score = self._selection_score(final_pred, final_comps)
        if best_score is None or final_score > best_score:
            best_score = final_score
            best_state = state
            best_pred = final_pred
            best_total = final_total.detach().clone()

        if self.cfg.return_best_by_metrics and best_state is not None:
            assert best_total is not None and best_pred is not None
            return self._finalize(
                design_id, best_state, best_total, best_pred, snapshots, early_terminated
            )
        return self._finalize(design_id, state, final_total, final_pred, snapshots, early_terminated)

    def _evaluate_state(
        self,
        state: PSSMState,
        contact_weights_dev: torch.Tensor,
        global_step: int,
        total_steps: int,
    ):
        pred = self.predictor.predict(state.pssm, self.target)

        if self.cfg.use_inverse_folding_loss:
            with torch.no_grad():
                if_logprobs = self.oracle.logprobs(pred.coords[pred.binder_slice].detach())
        else:
            if_logprobs = None

        comps = loss_components(
            pred=pred,
            binder_pssm=state.pssm,
            contact_weights=contact_weights_dev,
            if_logprobs=if_logprobs,
        )
        step_for_scale = min(max(global_step, 0), max(total_steps - 1, 0))
        cscale = contact_scale_at(step_for_scale, total_steps, self.cfg.contact_schedule)
        total = composite_loss(comps, self.cfg.loss_weights, contact_scale=cscale)
        return pred, comps, total

    def _selection_score(self, pred, comps: dict[str, torch.Tensor]) -> float:
        """Black-box structural ranking score for choosing the returned candidate.

        This score intentionally uses detached Protenix-derived metrics. It does
        not drive gradients; it only chooses the best observed PSSM/sequence.
        """
        binder_plddt = pred.plddt[pred.binder_slice].mean() / 100.0
        ipsae_value = 1.0 - comps["ipsae"]
        contact_quality = -comps["contact"]
        return float(
            (
                pred.iptm.detach()
                + ipsae_value.detach()
                + binder_plddt.detach()
                + contact_quality.detach()
                - comps["pae"].detach()
            ).item()
        )

    def _finalize(
        self,
        design_id: int,
        state: PSSMState,
        total_loss: torch.Tensor,
        pred,
        snapshots: list[StepSnapshot],
        early_terminated: bool,
    ) -> TrajectoryRecord:
        from .loss.terms import ipsae as _ipsae

        binder_plddt = float(pred.plddt[pred.binder_slice].mean().detach().item())
        binder_ipsae = float(_ipsae(pred, soft=False).detach().item())
        return TrajectoryRecord(
            design_id=design_id,
            final_pssm=state.pssm.detach().clone(),
            final_sequence=state.argmax_sequence(),
            final_loss=float(total_loss.detach().item()),
            final_iptm=float(pred.iptm.detach().item()),
            final_plddt=binder_plddt,
            final_ipsae=binder_ipsae,
            snapshots=snapshots,
            early_terminated=early_terminated,
        )


def write_trajectory_table(records: list[TrajectoryRecord], path: str | Path) -> None:
    """Flatten step-60 snapshots into a parquet table for later classifier training."""
    import pandas as pd

    rows = []
    for r in records:
        for snap in r.snapshots:
            row = {"design_id": r.design_id, "step": snap.step, **snap.features}
            row["final_iptm"] = r.final_iptm
            row["final_plddt"] = r.final_plddt
            row["final_ipsae"] = r.final_ipsae
            row["final_loss"] = r.final_loss
            row["early_terminated"] = r.early_terminated
            rows.append(row)
    df = pd.DataFrame(rows)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
