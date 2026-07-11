"""Three-phase optimization schedule and cosine annealing for the contact-weight scale."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class PhaseConfig:
    name: str
    n_steps: int
    lr: float
    sharpening_beta: float | None = None   # if set, apply logarithmic sharpening at start


@dataclass
class ThreePhaseSchedule:
    soft: PhaseConfig = field(default_factory=lambda: PhaseConfig(name="soft", n_steps=100, lr=0.1))
    sharpen: PhaseConfig = field(default_factory=lambda: PhaseConfig(name="sharpen", n_steps=50, lr=0.05, sharpening_beta=2.0))
    refine: PhaseConfig = field(default_factory=lambda: PhaseConfig(name="refine", n_steps=15, lr=0.02, sharpening_beta=4.0))

    def phases(self) -> list[PhaseConfig]:
        return [self.soft, self.sharpen, self.refine]

    @property
    def total_steps(self) -> int:
        return sum(p.n_steps for p in self.phases())


def cosine_anneal(step: int, total: int, start: float, end: float) -> float:
    """Cosine schedule from `start` (at step 0) to `end` (at step total-1)."""
    if total <= 1:
        return end
    cos = 0.5 * (1.0 + math.cos(math.pi * step / (total - 1)))
    return end + (start - end) * cos
