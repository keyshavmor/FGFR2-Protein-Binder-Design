"""Adapter layer over frozen pretrained models.

Both Protenix and SolubleMPNN are treated as frozen oracles. Abstract base
classes in `base.py` decouple the optimization loop from any one
implementation.
"""
from .base import (
    InverseFoldingOracle,
    PredictionResult,
    StructurePredictor,
)

__all__ = ["StructurePredictor", "InverseFoldingOracle", "PredictionResult"]
