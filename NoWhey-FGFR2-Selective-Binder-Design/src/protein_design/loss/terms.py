"""Individual loss terms.

All terms are minimized (lower = better). For "good is high" quantities like
ipTM and pLDDT, we negate / take 1-x. Each term is a scalar tensor with a
graph back to the binder PSSM.
"""
from __future__ import annotations

import torch

from ..adapters.base import PredictionResult


def iptm_loss(pred: PredictionResult) -> torch.Tensor:
    """Maximize ipTM. Loss = 1 - ipTM."""
    return 1.0 - pred.iptm


def plddt_loss(pred: PredictionResult, binder_only: bool = True) -> torch.Tensor:
    """Maximize pLDDT (binder by default). Loss = 1 - mean(pLDDT)/100."""
    plddt = pred.plddt[pred.binder_slice] if binder_only else pred.plddt
    return 1.0 - plddt.mean() / 100.0


def pae_loss(pred: PredictionResult, interface_only: bool = True) -> torch.Tensor:
    """Minimize PAE. By default uses only the binder<->target interface block."""
    pae = pred.pae
    if interface_only:
        block = pae[pred.binder_slice, pred.target_slice]
    else:
        block = pae
    return block.mean() / 30.0  # normalize to ~[0, 1]


def contact_loss(
    pred: PredictionResult,
    contact_weights: torch.Tensor,        # (L_target,) per-residue weights
    cutoff: float = 8.0,                  # Angstroms, CA-CA
    sharpness: float = 2.0,
) -> torch.Tensor:
    """Weighted-contact loss: encourage binder CAs to be near high-weight target residues.

    For each target residue t, contribute w_t * soft_indicator(min over binder of d_bt < cutoff).
    Loss = -mean over t (so minimization = more contacts at high-weight sites).
    """
    coords = pred.coords
    binder_ca = coords[pred.binder_slice, 1, :]   # (L_b, 3)
    target_ca = coords[pred.target_slice, 1, :]   # (L_t, 3)

    # pairwise distances binder <-> target, shape (L_t, L_b)
    d = torch.cdist(target_ca, binder_ca)

    # Soft "is in contact": sigmoid((cutoff - d) * sharpness)
    soft_contact = torch.sigmoid((cutoff - d) * sharpness)        # (L_t, L_b)
    # Probability target residue t has *some* binder contact.
    # Use soft-OR: 1 - prod(1 - p_i). Numerically stable in log-space.
    log1m = torch.log1p(-soft_contact.clamp(max=1 - 1e-6))         # (L_t, L_b)
    p_any = 1.0 - torch.exp(log1m.sum(dim=-1))                     # (L_t,)

    w = contact_weights.to(p_any)
    if w.sum() <= 0:
        return torch.tensor(0.0, device=p_any.device)
    weighted = (w * p_any).sum() / w.sum()
    return -weighted


def ipfn_loss(
    binder_pssm: torch.Tensor,             # (L_b, 20)
    if_logprobs: torch.Tensor,             # (L_b, 20) from inverse-folding oracle
) -> torch.Tensor:
    """Inverse-folding NLL of the soft binder sequence under the IF oracle.

    Computed as cross-entropy between binder_pssm and if_logprobs (treating
    if_logprobs as the "target" distribution under the structure). Caller
    can be on cpu while the oracle runs on gpu; we move logprobs onto the
    PSSM's device (logprobs are detached, so this is free).
    """
    if_logprobs = if_logprobs.to(binder_pssm.device)
    return -(binder_pssm * if_logprobs).sum(dim=-1).mean()


def _tm_d0(L: float, floor: float = 1.0) -> float:
    """TM-score normalization length. Clamped at L=19 so the cube root is finite."""
    L_eff = max(L, 19.0)
    return max(1.24 * (L_eff - 15.0) ** (1.0 / 3.0) - 1.8, floor)


def ipsae(
    pred: PredictionResult,
    d_thresh: float = 10.0,
    sharpness: float = 1.0,
    soft: bool = True,
) -> torch.Tensor:
    """Interface predicted SAE (Dunbrack 2024).

        ipSAE = (1 / N_iface) * sum_{(i,j) in iface} 1 / (1 + (PAE_ij / d0)^2)

    Interface = pairs (i in binder, j in target) with CA-CA distance < d_thresh.
    d0 follows the TM-score formula based on the smaller chain length.
    Higher = better; range [0, 1].

    `soft=True` uses a sigmoid mask so the metric is differentiable
    (use this in the loss). `soft=False` uses a hard cutoff (use this for
    logging / classifier features).
    """
    binder_ca = pred.coords[pred.binder_slice, 1, :]
    target_ca = pred.coords[pred.target_slice, 1, :]
    pae = pred.pae[pred.binder_slice, pred.target_slice]   # (L_b, L_t)

    d = torch.cdist(binder_ca, target_ca)                  # (L_b, L_t)
    if soft:
        iface_mask = torch.sigmoid((d_thresh - d) * sharpness)
    else:
        iface_mask = (d < d_thresh).to(pae.dtype)

    L = float(min(binder_ca.shape[0], target_ca.shape[0]))
    d0 = _tm_d0(L)

    sae_kernel = 1.0 / (1.0 + (pae / d0) ** 2)             # (L_b, L_t)
    num = (iface_mask * sae_kernel).sum()
    denom = iface_mask.sum().clamp(min=1e-6)
    return num / denom


def ipsae_loss(pred: PredictionResult) -> torch.Tensor:
    """Maximize ipSAE. Loss = 1 - ipSAE (differentiable variant)."""
    return 1.0 - ipsae(pred, soft=True)
