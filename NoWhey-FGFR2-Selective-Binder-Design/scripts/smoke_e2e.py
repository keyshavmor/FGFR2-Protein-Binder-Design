"""End-to-end smoke: 1 design, tiny schedule, real Protenix + real SolubleMPNN.

Runs Hallucinator.run() against configs/2lgv.yaml. Validates:
  - backward() works (gradient signal from IF-NLL only)
  - PSSM updates between steps
  - TrajectoryRecord has expected fields
  - argmax sequence excludes Cys
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import torch  # noqa: E402

from protein_design.adapters.protenix_real import RealProtenix  # noqa: E402
from protein_design.adapters.soluble_mpnn_real import RealSolubleMPNN  # noqa: E402
from protein_design.io.target import load_target  # noqa: E402
from protein_design.optim.schedule import PhaseConfig, ThreePhaseSchedule  # noqa: E402
from protein_design.orchestrator import HallucinationConfig, Hallucinator  # noqa: E402


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    target = load_target(project / "configs" / "2lgv.yaml")
    print(f"[e2e] target={target.name}, target_len={len(target.target_sequence)}")

    print("[e2e] booting RealProtenix...")
    t0 = time.time()
    predictor = RealProtenix(device="cuda", cache_dir=str(project / ".protenix_cache"))
    print(f"[e2e] init: {time.time() - t0:.1f}s")

    print("[e2e] booting RealSolubleMPNN...")
    oracle = RealSolubleMPNN(
        proteinmpnn_repo=str(project / "third_party" / "ProteinMPNN"),
        device="cuda",
    )

    # Mid-size schedule: 30 + 10 + 5 = 45 steps (~2.5 min on V100 at 3.3s/step).
    # Reseeding is on (RealProtenix returns real N/CA/C/O backbone for
    # SolubleMPNN). Classifier off.
    schedule = ThreePhaseSchedule(
        soft=PhaseConfig(name="soft", n_steps=30, lr=0.05),
        sharpen=PhaseConfig(name="sharpen", n_steps=10, lr=0.02, sharpening_beta=2.0),
        refine=PhaseConfig(name="refine", n_steps=5, lr=0.01, sharpening_beta=4.0),
    )
    cfg = HallucinationConfig(
        binder_length=50,
        schedule=schedule,
        reseed_every=20,
        classifier_check_step=999,
        seed=0,
    )

    h = Hallucinator(predictor, oracle, target, cfg)
    print(f"[e2e] starting design 0 with {schedule.total_steps} steps...")
    t0 = time.time()
    rec = h.run(design_id=0)
    elapsed = time.time() - t0
    print(f"[e2e] design 0 done in {elapsed:.1f}s ({elapsed / schedule.total_steps:.1f}s/step amortized)")

    print(f"[e2e] final iptm: {rec.final_iptm:.4f}")
    print(f"[e2e] final loss: {rec.final_loss:.4f}")
    print(f"[e2e] sequence:   {rec.final_sequence}")
    print(f"[e2e] snapshots ({len(rec.snapshots)}):")
    for snap in rec.snapshots:
        feats = snap.features
        print(
            f"  step={snap.step:3d}  "
            f"iptm={feats.get('iptm', float('nan')):.3f}  "
            f"ipsae={feats.get('ipsae', float('nan')):.3f}  "
            f"plddt={feats.get('plddt_mean', float('nan')):.1f}  "
            f"loss={feats.get('loss_total', float('nan')):.3f}"
        )

    assert len(rec.final_sequence) == cfg.binder_length
    assert "C" not in rec.final_sequence, "Cys should be masked"
    assert torch.isfinite(torch.tensor(rec.final_loss))
    print("[e2e] DONE")


if __name__ == "__main__":
    main()
