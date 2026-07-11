"""Real Protenix adapter — black-box evaluator (Option A).

Protenix is wrapped as a no-grad evaluator. Each `predict()` call:
  1. Argmaxes `binder_pssm` to a 1-letter sequence (gradient does NOT flow
     through Protenix; the architecture is a diffusion sampler with no
     practical autograd path).
  2. Builds an in-memory Protenix sample dict (target chain + binder chain,
     plus any ions in TargetSpec).
  3. Runs `InferenceDataset.process_one` → `InferenceRunner.predict`.
  4. Extracts real (N, CA, C, O) backbone, iptm, plddt, pae as detached
     tensors and packs them into a `PredictionResult`.

The differentiable signal in the optimization loop comes from
`SolubleMPNN`'s IF-NLL term (which uses the detached coords as input).
ipTM/pLDDT/PAE/contact/ipSAE become per-step *metrics* — autograd treats
them as constants w.r.t. binder_pssm.
"""
from __future__ import annotations

# IMPORTANT: install LayerNorm shim before any protenix imports.
from .. import _protenix_patches  # noqa: F401
from ..constants import AA20

import json
import os
from pathlib import Path
from typing import Any, Mapping, Optional

import numpy as np
import torch

from ..io.target import TargetSpec
from .base import PredictionResult, StructurePredictor


_DEFAULT_MODEL = "protenix_mini_default_v0.5.0"


def _build_protenix_configs(
    model_name: str,
    input_json_path: str,
    dump_dir: str,
    use_msa: bool = False,
    use_template: bool = False,
    use_rna_msa: bool = False,
) -> Any:
    """Mirror runner.inference.run() config-building, programmatic form."""
    from configs.configs_base import configs as configs_base
    from configs.configs_data import data_configs
    from configs.configs_inference import inference_configs
    from configs.configs_model_type import model_configs
    from protenix.config.config import parse_configs

    base = {**configs_base, **{"data": data_configs}, **inference_configs}
    arg_str = (
        f"--model_name {model_name} "
        f"--input_json_path {input_json_path} "
        f"--dump_dir {dump_dir} "
        f"--use_msa {'true' if use_msa else 'false'} "
        f"--use_template {'true' if use_template else 'false'} "
        f"--use_rna_msa {'true' if use_rna_msa else 'false'} "
    )
    cfg = parse_configs(configs=base, arg_str=arg_str, fill_required_with_null=True)

    base2 = {**configs_base, **{"data": data_configs}, **inference_configs}

    def _deep_update(d, u):
        for k, v in u.items():
            if isinstance(v, Mapping) and k in d and isinstance(d[k], Mapping):
                _deep_update(d[k], v)
            else:
                d[k] = v
        return d

    _deep_update(base2, model_configs[model_name])
    cfg = parse_configs(configs=base2, arg_str=arg_str, fill_required_with_null=True)

    from runner.inference import update_gpu_compatible_configs
    cfg = update_gpu_compatible_configs(cfg)
    return cfg


def _seq_from_pssm(binder_pssm: torch.Tensor) -> str:
    """Argmax PSSM → 1-letter sequence over AA20."""
    idx = binder_pssm.detach().argmax(dim=-1).cpu().tolist()
    return "".join(AA20[i] for i in idx)


def _build_sample_dict(target: TargetSpec, binder_seq: str, name: str) -> dict:
    """Construct a Protenix input sample dict in memory.

    Sequences are stripped of whitespace; YAML's `>` block scalar leaves a
    trailing newline that the upstream tokenizer rejects with KeyError.
    """
    target_seq = "".join(target.target_sequence.split())
    binder_seq = "".join(binder_seq.split())
    sequences: list[dict[str, Any]] = [
        {"proteinChain": {
            "sequence": target_seq,
            "count": 1,
            "id": ["A"],
        }},
        {"proteinChain": {
            "sequence": binder_seq,
            "count": 1,
            "id": ["B"],
        }},
    ]
    # Ions: TargetSpec.ions is a list of {element, count, coordinating}; Protenix
    # accepts ligands keyed by CCD code (e.g. "CCD_ZN"). Coordinating residues are
    # ignored here — they only inform the contact_weights schedule, not the predictor.
    for ion in target.ions or []:
        sequences.append({"ligand": {
            "ligand": f"CCD_{ion.element.upper()}",
            "count": int(ion.count),
        }})
    return {"name": name, "sequences": sequences}


class RealProtenix(StructurePredictor):
    """Black-box Protenix evaluator. Output tensors are detached from autograd.

    Args:
        weights_path: Optional explicit path to a checkpoint .pt file. If None,
            Protenix will download the named model on first use.
        device: torch device.
        model_name: Protenix model identifier (default: protenix_mini_default_v0.5.0).
        cache_dir: where Protenix stores caches and weights (PROTENIX_ROOT_DIR
            equivalent). If None, uses the env var or ~/.
    """

    def __init__(
        self,
        weights_path: Optional[str] = None,
        device: str = "cuda",
        model_name: str = _DEFAULT_MODEL,
        cache_dir: Optional[str] = None,
    ) -> None:
        if cache_dir:
            os.environ["PROTENIX_ROOT_DIR"] = str(cache_dir)
        self.device = torch.device(device)
        self.model_name = model_name
        self._weights_path = weights_path
        self._configs = None
        self._runner = None
        self._dataset = None  # holds InferenceDataset configured with a placeholder JSON
        self._scratch_dir: Optional[Path] = None
        self._load()

    def _load(self) -> None:
        from protenix.data.inference.infer_dataloader import InferenceDataset
        from runner.inference import InferenceRunner, download_inference_cache

        # Build a placeholder JSON so InferenceDataset can initialize. We bypass
        # the dataset's input list at predict-time via process_one(sample_dict).
        cache_root = Path(os.environ.get("PROTENIX_ROOT_DIR", str(Path.home())))
        scratch = cache_root / "_realprotenix_scratch"
        scratch.mkdir(parents=True, exist_ok=True)
        self._scratch_dir = scratch
        placeholder = scratch / "placeholder.json"
        placeholder.write_text(json.dumps([{
            "name": "placeholder",
            "sequences": [{"proteinChain": {"sequence": "AG", "count": 1, "id": ["A"]}}],
        }]))

        cfg = _build_protenix_configs(
            model_name=self.model_name,
            input_json_path=str(placeholder),
            dump_dir=str(scratch / "dump"),
        )
        if self._weights_path is not None:
            cfg.load_checkpoint_dir = str(Path(self._weights_path).parent)
            # Protenix expects f"{model_name}.pt" in load_checkpoint_dir.
            ckpt_name = Path(self._weights_path).name
            assert ckpt_name == f"{self.model_name}.pt", (
                f"weights filename {ckpt_name!r} does not match model_name "
                f"{self.model_name!r}; expected {self.model_name}.pt."
            )
        download_inference_cache(cfg)
        self._configs = cfg
        self._runner = InferenceRunner(cfg)
        self._dataset = InferenceDataset(cfg)

    @torch.no_grad()
    def predict(self, binder_pssm: torch.Tensor, target: TargetSpec) -> PredictionResult:
        from runner.inference import update_inference_configs

        binder_seq = _seq_from_pssm(binder_pssm)
        sample = _build_sample_dict(target, binder_seq, name=f"binder_L{len(binder_seq)}")
        data, atom_array, _ = self._dataset.process_one(sample)

        cfg2 = update_inference_configs(self._configs, data["N_token"].item())
        self._runner.update_model_configs(cfg2)
        pred = self._runner.predict(data)

        # Pick best sample by ranking_score.
        sc_list = pred["summary_confidence"]
        ranking = torch.stack([d["ranking_score"] for d in sc_list])
        best = int(ranking.argmax().item())

        coord_atom = pred["coordinate"][best].detach()  # [N_atom, 3]
        feat = data["input_feature_dict"]
        atom_to_token = feat["atom_to_token_idx"].to(coord_atom.device).long()

        # Per-token plddt: average atom_plddt over each token's atoms (atom_plddt
        # is in [0, 1]; convention in the rest of the code is [0, 100]).
        atom_plddt = pred["full_data"][best]["atom_plddt"].detach().to(coord_atom.device)
        N_token = int(feat["asym_id"].shape[-1])
        token_plddt_sum = torch.zeros(N_token, dtype=torch.float32, device=coord_atom.device)
        token_atom_count = torch.zeros(N_token, dtype=torch.float32, device=coord_atom.device)
        token_plddt_sum.scatter_add_(0, atom_to_token, atom_plddt.float())
        token_atom_count.scatter_add_(0, atom_to_token, torch.ones_like(atom_plddt, dtype=torch.float32))
        plddt_per_token = (token_plddt_sum / token_atom_count.clamp(min=1)) * 100.0  # [N_token]

        # Per-token PAE.
        token_pae = pred["full_data"][best]["token_pair_pae"].detach().to(coord_atom.device).float()  # [N_token, N_token]

        # ipTM scalar.
        iptm = sc_list[best]["iptm"].detach().to(coord_atom.device).float()

        # Chain assignment: target is asym_id == first_id, binder is the next.
        # Protein chains come first in our sample_dict (target, then binder); ligands
        # follow. We slice protein-only tokens via has_frame, which is True for
        # protein tokens in Protenix's featurization.
        asym_id = feat["asym_id"].to(coord_atom.device).long()
        has_frame = feat["has_frame"].to(coord_atom.device).bool()
        unique_ids = torch.unique(asym_id)
        protein_chain_ids = [int(i.item()) for i in unique_ids if has_frame[asym_id == i].any()]
        if len(protein_chain_ids) < 2:
            raise RuntimeError(
                f"Expected ≥2 protein chains (target + binder), found "
                f"{len(protein_chain_ids)}; check sample_dict construction."
            )
        target_id, binder_id = protein_chain_ids[0], protein_chain_ids[1]
        target_token_mask = (asym_id == target_id) & has_frame
        binder_token_mask = (asym_id == binder_id) & has_frame
        t_idx = target_token_mask.nonzero(as_tuple=True)[0]
        b_idx = binder_token_mask.nonzero(as_tuple=True)[0]
        target_slice = slice(int(t_idx.min().item()), int(t_idx.max().item()) + 1)
        binder_slice = slice(int(b_idx.min().item()), int(b_idx.max().item()) + 1)

        # Build real (N_token, 4, 3) backbone tensor in [N, CA, C, O] order.
        # Protenix's atom_array carries per-atom name annotations and is in the
        # same order as `coord_atom`, so we can scatter coords into a per-token
        # backbone slot by joining on atom_name and atom_to_token_idx.
        # Non-protein tokens (ligands/ions) keep zero coords; they fall outside
        # binder_slice and target_slice and are unused downstream.
        atom_name_np = np.asarray(atom_array.atom_name)        # length N_atom
        backbone = torch.zeros(N_token, 4, 3, dtype=torch.float32, device=coord_atom.device)
        for k, bn in enumerate(("N", "CA", "C", "O")):
            sel = torch.from_numpy(atom_name_np == bn).to(coord_atom.device)
            if not sel.any():
                continue
            atom_idx = sel.nonzero(as_tuple=True)[0]
            tok_idx = atom_to_token[atom_idx]
            keep = has_frame[tok_idx]
            if not keep.any():
                continue
            atom_idx = atom_idx[keep]
            tok_idx = tok_idx[keep]
            backbone[tok_idx, k] = coord_atom[atom_idx].float()

        ca_mask = has_frame.clone()

        return PredictionResult(
            coords=backbone,
            ca_mask=ca_mask,
            iptm=iptm,
            plddt=plddt_per_token,
            pae=token_pae,
            binder_slice=binder_slice,
            target_slice=target_slice,
        )
