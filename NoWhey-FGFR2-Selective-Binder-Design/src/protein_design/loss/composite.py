"""Composite loss combining ipTM, pLDDT, PAE, weighted contact, ipSAE, and inverse folding.

Gradient-flow note: with the real Protenix adapter (Option A: black-box
evaluator, no autograd through the diffusion sampler), the structural
terms (iptm/plddt/pae/contact/ipsae) all read detached tensors and
therefore contribute zero gradient w.r.t. the binder PSSM. Only `ipfn`
(inverse-folding NLL) has a live gradient path via SolubleMPNN's
logprobs. The structural terms remain useful as **per-step metrics** for
ranking, early termination, and trajectory features.

Practical implication: keep `LossWeights.ipfn` strictly positive when
running with `RealProtenix`, and set `HallucinationConfig.use_inverse_folding_loss=True`
(both are defaults), otherwise `total.backward()` will raise.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch

from ..adapters.base import PredictionResult
from .terms import contact_loss, ipfn_loss, ipsae_loss, iptm_loss, pae_loss, plddt_loss


@dataclass
class LossWeights:
    iptm: float = 1.0
    plddt: float = 0.5
    pae: float = 0.5
    contact: float = 1.0
    ipsae: float = 1.0
    ipfn: float = 0.3


def loss_components(
    pred: PredictionResult,
    binder_pssm: torch.Tensor,
    contact_weights: torch.Tensor,
    if_logprobs: torch.Tensor | None,
) -> dict[str, torch.Tensor]:
    comps = {
        "iptm": iptm_loss(pred),
        "plddt": plddt_loss(pred),
        "pae": pae_loss(pred),
        "contact": contact_loss(pred, contact_weights),
        "ipsae": ipsae_loss(pred),
    }
    if if_logprobs is not None:
        comps["ipfn"] = ipfn_loss(binder_pssm, if_logprobs)
    return comps


def composite_loss(
    components: dict[str, torch.Tensor],
    weights: LossWeights,
    contact_scale: float = 1.0,
) -> torch.Tensor:
    """Sum components with weights. `contact_scale` lets the contact term be
    annealed externally (e.g. cosine schedule from 2x -> 1x)."""
    total = (
        weights.iptm * components["iptm"]
        + weights.plddt * components["plddt"]
        + weights.pae * components["pae"]
        + weights.contact * contact_scale * components["contact"]
        + weights.ipsae * components["ipsae"]
    )
    if "ipfn" in components:
        total = total + weights.ipfn * components["ipfn"]
    return total
