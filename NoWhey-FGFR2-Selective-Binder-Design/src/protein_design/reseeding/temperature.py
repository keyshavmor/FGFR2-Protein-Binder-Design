"""Reseeding temperature distribution.

Calibrated to maximize hit rate per the strategy spec:
    T=0.01  -> 70% of designs   (very sharp, near argmax)
    T=0.1   -> 15%
    T=0.5   -> 10%
    T=1.0   -> 5%               (most exploratory)
"""
from __future__ import annotations

import random

RESEED_TEMPERATURE_DIST: list[tuple[float, float]] = [
    (0.01, 0.70),
    (0.1, 0.15),
    (0.5, 0.10),
    (1.0, 0.05),
]


def sample_temperature(rng: random.Random | None = None) -> float:
    r = rng or random
    u = r.random()
    cum = 0.0
    for t, p in RESEED_TEMPERATURE_DIST:
        cum += p
        if u <= cum:
            return t
    return RESEED_TEMPERATURE_DIST[-1][0]
