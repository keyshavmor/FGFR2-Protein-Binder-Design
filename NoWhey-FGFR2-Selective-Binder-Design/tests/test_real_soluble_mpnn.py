"""Smoke test for the real SolubleMPNN adapter.

Skipped automatically if the ProteinMPNN repo is not present.
"""
from pathlib import Path

import pytest
import torch

REPO = Path("third_party/ProteinMPNN")
WEIGHTS = REPO / "soluble_model_weights" / "v_48_020.pt"

pytestmark = pytest.mark.skipif(
    not WEIGHTS.exists(),
    reason="ProteinMPNN repo + soluble weights not present",
)


def _backbone(L: int) -> torch.Tensor:
    """Build a synthetic extended backbone (L, 4, 3) with [N, CA, C, O] order."""
    ca = torch.arange(L).float()[:, None] * torch.tensor([3.8, 0.0, 0.0])
    n_off = torch.tensor([-1.46, 0.0, 0.0])
    c_off = torch.tensor([1.52, 0.0, 0.0])
    o_off = torch.tensor([2.50, 1.20, 0.0])
    return torch.stack([ca + n_off, ca, ca + c_off, ca + o_off], dim=1)


def test_real_soluble_mpnn_shape_and_normalization():
    from protein_design.adapters.soluble_mpnn_real import RealSolubleMPNN

    oracle = RealSolubleMPNN()
    coords = _backbone(20)
    lp = oracle.logprobs(coords)
    assert lp.shape == (20, 20)
    probs = lp.exp()
    assert torch.allclose(probs.sum(-1), torch.ones(20), atol=1e-5)
    assert (lp <= 0).all()
    assert torch.isfinite(lp).all()


def test_real_soluble_mpnn_deterministic():
    """Same coords + same seed should give identical logprobs."""
    from protein_design.adapters.soluble_mpnn_real import RealSolubleMPNN

    coords = _backbone(15)
    lp1 = RealSolubleMPNN(seed=42).logprobs(coords)
    lp2 = RealSolubleMPNN(seed=42).logprobs(coords)
    assert torch.allclose(lp1, lp2, atol=1e-6)
