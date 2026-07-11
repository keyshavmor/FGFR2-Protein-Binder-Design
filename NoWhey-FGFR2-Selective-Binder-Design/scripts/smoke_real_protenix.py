"""End-to-end RealProtenix.predict smoke test.

Loads configs/2lgv.yaml as a target, builds a uniform binder PSSM,
and validates the PredictionResult shape + types.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import torch  # noqa: E402

from protein_design.adapters.protenix_real import RealProtenix  # noqa: E402
from protein_design.io.target import load_target  # noqa: E402


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    target = load_target(project / "configs" / "2lgv.yaml")
    print(f"[smoke] target name={target.name}, len={len(target.target_sequence)}, ions={[(i.element, i.count) for i in target.ions]}")

    # Uniform PSSM over AA20 for a 30-residue binder.
    L_b = 30
    binder_pssm = torch.full((L_b, 20), 1.0 / 20.0)

    print("[smoke] constructing RealProtenix (downloads + boots InferenceRunner)...")
    t0 = time.time()
    predictor = RealProtenix(
        device="cuda",
        cache_dir=str(project / ".protenix_cache"),
    )
    print(f"[smoke] init: {time.time() - t0:.1f}s")

    print("[smoke] first predict() call...")
    t0 = time.time()
    pred = predictor.predict(binder_pssm, target)
    print(f"[smoke] predict #1: {time.time() - t0:.2f}s")

    L_t = len(target.target_sequence)
    n_ion_tokens = sum(int(ion.count) for ion in target.ions)
    L_total_expected = L_t + L_b + n_ion_tokens
    print(f"[smoke] expected L_total={L_total_expected} (target={L_t} + binder={L_b} + ions={n_ion_tokens})")
    print(f"[smoke] coords:    {tuple(pred.coords.shape)} dtype={pred.coords.dtype} req_grad={pred.coords.requires_grad}")
    print(f"[smoke] iptm:      {float(pred.iptm):.4f}")
    print(f"[smoke] plddt:     shape={tuple(pred.plddt.shape)} mean={float(pred.plddt.mean()):.2f}")
    print(f"[smoke] pae:       shape={tuple(pred.pae.shape)} mean={float(pred.pae.mean()):.2f}")
    print(f"[smoke] target_slice={pred.target_slice}, binder_slice={pred.binder_slice}")
    print(f"[smoke] target len from slice: {pred.target_slice.stop - pred.target_slice.start}")
    print(f"[smoke] binder len from slice: {pred.binder_slice.stop - pred.binder_slice.start}")

    assert pred.coords.shape[0] == L_total_expected, f"coords L mismatch: {pred.coords.shape[0]} vs {L_total_expected}"
    assert pred.coords.shape[1] >= 2, "coords must expose CA at index 1"
    assert pred.iptm.numel() == 1
    assert 0.0 <= float(pred.iptm) <= 1.0
    assert pred.plddt.shape == (L_total_expected,)
    assert pred.pae.shape == (L_total_expected, L_total_expected)
    assert pred.target_slice.stop - pred.target_slice.start == L_t
    assert pred.binder_slice.stop - pred.binder_slice.start == L_b

    print("[smoke] second predict() call to confirm warm-call latency...")
    t0 = time.time()
    pred2 = predictor.predict(binder_pssm, target)
    print(f"[smoke] predict #2: {time.time() - t0:.2f}s, iptm={float(pred2.iptm):.4f}")

    print("[smoke] DONE")


if __name__ == "__main__":
    main()
