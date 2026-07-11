"""Oracle-in-the-loop reseeding.

Procedure (called periodically during optimization):
  1. Take the current predicted complex.
  2. Slice out the binder chain coordinates.
  3. Score with SolubleMPNN -> per-residue, per-AA log-probabilities.
  4. Temperature-scale these (T sampled from the calibrated distribution) and
     return a new PSSMState to restart optimization from.
"""
from __future__ import annotations

import torch

from ..adapters.base import InverseFoldingOracle, PredictionResult
from ..optim.pssm import PSSMState


def reseed_pssm_from_structure(
    pred: PredictionResult,
    oracle: InverseFoldingOracle,
    temperature: float,
) -> PSSMState:
    """Build a structure-informed PSSM by inverse-folding the current binder."""
    binder_coords = pred.coords[pred.binder_slice].detach()
    with torch.no_grad():
        logprobs = oracle.logprobs(binder_coords)
    return PSSMState.from_logprobs(logprobs, temperature=temperature)
