"""Abstract interfaces for the structure predictor and inverse-folding oracle."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import torch

from ..io.target import TargetSpec


@dataclass
class PredictionResult:
    """Differentiable structure-prediction output.

    Tensors are kept attached to the autograd graph so gradients flow back to
    the input PSSM. Shapes:
      coords:   (L_total, atoms_per_res, 3)   atoms_per_res may be 4 (N,CA,C,O) or larger
      ca_mask:  (L_total,) bool
      iptm:     scalar tensor in [0, 1]
      plddt:    (L_total,) in [0, 100]
      pae:      (L_total, L_total) in Angstroms
      binder_slice: slice into L_total selecting the binder chain
      target_slice: slice selecting the target chain
    """
    coords: torch.Tensor
    ca_mask: torch.Tensor
    iptm: torch.Tensor
    plddt: torch.Tensor
    pae: torch.Tensor
    binder_slice: slice
    target_slice: slice


class StructurePredictor(ABC):
    """Differentiable structure predictor (Protenix-shaped)."""

    @abstractmethod
    def predict(
        self,
        binder_pssm: torch.Tensor,   # (L_binder, 20) probabilities
        target: TargetSpec,
    ) -> PredictionResult:
        """Run a forward pass. The graph from `binder_pssm` to outputs must be
        differentiable so the loss can backprop into the PSSM."""
        ...


class InverseFoldingOracle(ABC):
    """Inverse-folding model (SolubleMPNN-shaped). Used for two purposes:
    (1) computing inverse-folding NLL as a loss term;
    (2) producing structure-informed PSSMs for reseeding.
    """

    @abstractmethod
    def score(
        self,
        coords: torch.Tensor,        # (L_binder, atoms_per_res, 3) — binder only
        seq: torch.Tensor | None = None,  # (L_binder,) integer seq, optional
    ) -> torch.Tensor:
        """Return per-residue, per-AA log-probabilities. Shape (L_binder, 20)."""
        ...

    @abstractmethod
    def logprobs(
        self,
        coords: torch.Tensor,
    ) -> torch.Tensor:
        """Convenience: per-residue log-probs without conditioning on a sequence."""
        ...
