"""Trajectory feature extraction for the early-termination classifier.

We snapshot scalar features at a fixed step (default 60 of 165). Features are
intentionally cheap and shallow — this is a logistic regression, not a neural
net.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch

from ..adapters.base import PredictionResult
from ..loss.terms import ipsae

TRAJECTORY_FEATURE_NAMES: list[str] = [
    "iptm",
    "ipsae",
    "plddt_mean",
    "plddt_min",
    "pae_interface_mean",
    "pae_interface_max",
    "n_contacts_weighted",
    "loss_total",
    "loss_iptm",
    "loss_plddt",
    "loss_pae",
    "loss_contact",
    "loss_ipsae",
]


@dataclass
class StepSnapshot:
    step: int
    features: dict[str, float]


def extract_features_at_step(
    step: int,
    pred: PredictionResult,
    loss_components: dict[str, torch.Tensor],
    loss_total: torch.Tensor,
    contact_weights: torch.Tensor,
) -> StepSnapshot:
    binder = pred.binder_slice
    target = pred.target_slice

    plddt = pred.plddt[binder]
    pae_block = pred.pae[binder, target]

    binder_ca = pred.coords[binder, 1, :]
    target_ca = pred.coords[target, 1, :]
    d = torch.cdist(target_ca, binder_ca)
    contact = (d < 8.0).any(dim=-1).to(torch.float32)
    n_contacts_weighted = float((contact_weights.to(contact) * contact).sum().item())

    with torch.no_grad():
        ipsae_value = float(ipsae(pred, soft=False).item())

    feats = {
        "iptm": float(pred.iptm.detach().item()),
        "ipsae": ipsae_value,
        "plddt_mean": float(plddt.detach().mean().item()),
        "plddt_min": float(plddt.detach().min().item()),
        "pae_interface_mean": float(pae_block.detach().mean().item()),
        "pae_interface_max": float(pae_block.detach().max().item()),
        "n_contacts_weighted": n_contacts_weighted,
        "loss_total": float(loss_total.detach().item()),
        "loss_iptm": float(loss_components["iptm"].detach().item()),
        "loss_plddt": float(loss_components["plddt"].detach().item()),
        "loss_pae": float(loss_components["pae"].detach().item()),
        "loss_contact": float(loss_components["contact"].detach().item()),
        "loss_ipsae": float(loss_components["ipsae"].detach().item()),
    }
    return StepSnapshot(step=step, features=feats)
