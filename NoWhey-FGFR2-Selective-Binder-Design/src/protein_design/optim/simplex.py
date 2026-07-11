"""Projection onto the probability simplex.

Uses the closed-form sort-based algorithm from Wang & Carreira-Perpinan (2013):
    https://arxiv.org/abs/1309.1541
Vectorized over leading dimensions; projects along the last dim.

Math sketch: given v in R^K, find tau s.t. y = max(v - tau, 0) has sum 1.
Sort v desc as u, compute cumulative sums, find rho = max{j : u_j - (cumsum_j - 1)/j > 0},
then tau = (cumsum_rho - 1) / rho.
"""
from __future__ import annotations

import torch


def project_to_simplex(v: torch.Tensor, mask: torch.Tensor | None = None) -> torch.Tensor:
    """Project each row of `v` onto the unit simplex.

    Args:
        v: (..., K) tensor of unconstrained values.
        mask: optional (K,) boolean mask. False positions are forced to 0
            and excluded from the simplex (their probability is 0).

    Returns:
        Tensor of same shape, each row sums to 1, all entries >= 0.
    """
    if mask is not None:
        # zero out masked dims by sending them to -inf-ish before projecting,
        # then explicitly zero after.
        very_neg = torch.full_like(v, -1e9)
        v_eff = torch.where(mask, v, very_neg)
    else:
        v_eff = v

    K = v_eff.shape[-1]
    # Sort descending along last dim.
    u, _ = torch.sort(v_eff, dim=-1, descending=True)
    cssv = torch.cumsum(u, dim=-1) - 1.0
    rho_range = torch.arange(1, K + 1, device=v.device, dtype=v.dtype)
    cond = u - cssv / rho_range > 0
    # rho = number of True entries along last dim, which equals the index (1-based)
    # of the last True. Sum gives count = rho.
    rho = cond.to(torch.long).sum(dim=-1, keepdim=True).clamp(min=1)
    # Gather the cssv at rho-1 (0-based).
    tau = torch.gather(cssv, -1, rho - 1) / rho.to(v.dtype)

    out = (v_eff - tau).clamp(min=0.0)
    if mask is not None:
        out = torch.where(mask, out, torch.zeros_like(out))
    return out
