"""Contact-weight builder + schedules.

Per-residue weights on the *target* surface are loaded from YAML. We support
three schedule modes during optimization:
  - fixed:   weight scale = 1 throughout
  - heavy:   weight scale = 4 throughout
  - cosine:  decay from 2.0 to 1.0 over the trajectory (avoids gradient
             instability in the sharpening phase)
"""
from __future__ import annotations

from typing import Literal

import torch

from .optim.schedule import cosine_anneal

ScheduleMode = Literal["fixed", "heavy", "cosine"]


def build_weight_tensor(weights: list[float]) -> torch.Tensor:
    return torch.tensor(weights, dtype=torch.float32)


def contact_scale_at(step: int, total: int, mode: ScheduleMode) -> float:
    if mode == "fixed":
        return 1.0
    if mode == "heavy":
        return 4.0
    if mode == "cosine":
        return cosine_anneal(step, total, start=2.0, end=1.0)
    raise ValueError(f"unknown schedule mode: {mode}")
