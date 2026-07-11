"""ipSAE: shape, range, and gradient sanity."""
import torch

from protein_design.adapters.base import PredictionResult
from protein_design.loss.terms import _tm_d0, ipsae, ipsae_loss


def _build_pred(L_b: int, L_t: int, pae_value: float, ca_dist: float, requires_grad: bool = False):
    """Build a synthetic PredictionResult with controllable PAE and CA-CA distance."""
    L = L_b + L_t
    coords = torch.zeros(L, 4, 3)
    # Place binder CAs along x at y=0; target CAs along x at y=ca_dist.
    coords[:L_b, 1, 0] = torch.arange(L_b, dtype=torch.float32) * 1.0
    coords[L_b:, 1, 0] = torch.arange(L_t, dtype=torch.float32) * 1.0
    coords[L_b:, 1, 1] = ca_dist
    pae = torch.full((L, L), float(pae_value))
    if requires_grad:
        pae = pae.clone().requires_grad_(True)
    return PredictionResult(
        coords=coords,
        ca_mask=torch.ones(L, dtype=torch.bool),
        iptm=torch.tensor(0.5),
        plddt=torch.full((L,), 80.0),
        pae=pae,
        binder_slice=slice(0, L_b),
        target_slice=slice(L_b, L),
    )


def test_ipsae_range_and_pae_monotonic():
    low_pae = _build_pred(L_b=20, L_t=20, pae_value=2.0, ca_dist=5.0)
    high_pae = _build_pred(L_b=20, L_t=20, pae_value=20.0, ca_dist=5.0)
    s_low = ipsae(low_pae, soft=False)
    s_high = ipsae(high_pae, soft=False)
    assert 0.0 <= s_high.item() <= s_low.item() <= 1.0
    assert s_low.item() > s_high.item() + 0.1   # low PAE -> higher ipSAE


def test_ipsae_zero_when_no_interface():
    far = _build_pred(L_b=20, L_t=20, pae_value=2.0, ca_dist=50.0)
    s = ipsae(far, soft=False)
    # No CA-CA pairs within 10A -> denominator is 0; the clamp gives a small
    # finite value but with zero numerator we get 0 exactly.
    assert s.item() == 0.0


def test_ipsae_loss_is_one_minus_metric():
    pred = _build_pred(L_b=20, L_t=20, pae_value=5.0, ca_dist=5.0)
    s = ipsae(pred, soft=True).item()
    loss = ipsae_loss(pred).item()
    assert abs((1.0 - s) - loss) < 1e-6


def test_ipsae_loss_is_differentiable_through_pae():
    pred = _build_pred(L_b=15, L_t=15, pae_value=4.0, ca_dist=5.0, requires_grad=True)
    loss = ipsae_loss(pred)
    loss.backward()
    assert pred.pae.grad is not None
    assert (pred.pae.grad != 0).any()


def test_tm_d0_clamps():
    assert _tm_d0(5) > 0
    assert _tm_d0(100) > _tm_d0(20)
