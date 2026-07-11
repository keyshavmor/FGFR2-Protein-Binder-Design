"""Logistic-regression classifier for trajectory-based early termination.

This is the only "trained" component. It is a sklearn LogisticRegression over
~11 scalar features captured at step 60 of 165. Trained once on a corpus of
completed runs labeled as success/failure.

Threshold selection: we pick the largest threshold such that no positive
(eventual hit) is misclassified as a fail on the training set — i.e. zero
false negatives. This is conservative on purpose: false positives waste compute
but false negatives discard real hits.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from .features import TRAJECTORY_FEATURE_NAMES


@dataclass
class EarlyTerminationClassifier:
    scaler: StandardScaler
    model: LogisticRegression
    threshold: float                     # P(fail) above which we terminate
    feature_names: list[str]

    def predict_fail_prob(self, features: dict[str, float]) -> float:
        x = np.array([[features[name] for name in self.feature_names]])
        x = self.scaler.transform(x)
        # We treat label=1 as "fail" (to terminate). Probability of class 1.
        return float(self.model.predict_proba(x)[0, 1])

    def should_terminate(self, features: dict[str, float]) -> bool:
        return self.predict_fail_prob(features) >= self.threshold

    def save(self, path: str | Path) -> None:
        import joblib
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "scaler": self.scaler,
                "model": self.model,
                "threshold": self.threshold,
                "feature_names": self.feature_names,
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path) -> "EarlyTerminationClassifier":
        import joblib
        d = joblib.load(path)
        return cls(**d)


def train_classifier(
    trajectory_table: pd.DataFrame,
    label_col: str = "is_failure",
    feature_names: list[str] | None = None,
    target_false_negative_rate: float = 0.0,
) -> EarlyTerminationClassifier:
    """Train and pick a threshold with FN rate <= target_false_negative_rate."""
    feature_names = feature_names or TRAJECTORY_FEATURE_NAMES
    missing = [name for name in (*feature_names, label_col) if name not in trajectory_table.columns]
    if missing:
        raise ValueError(f"trajectory table is missing required columns: {missing}")
    X = trajectory_table[feature_names].to_numpy(dtype=np.float64)
    y = trajectory_table[label_col].to_numpy(dtype=np.int64)
    classes = np.unique(y)
    if classes.size < 2:
        raise ValueError(
            "training the early-termination classifier requires both success and "
            f"failure examples; found labels {classes.tolist()}"
        )

    scaler = StandardScaler().fit(X)
    Xs = scaler.transform(X)

    model = LogisticRegression(max_iter=1000, class_weight="balanced")
    model.fit(Xs, y)
    fail_probs = model.predict_proba(Xs)[:, 1]

    # We want largest threshold such that no eventual-hit (y==0) gets terminated.
    # i.e. threshold > max fail_prob over positives (y==0).
    pos_probs = fail_probs[y == 0]
    if pos_probs.size == 0:
        threshold = 0.5
    else:
        # Smallest gap above pos_probs.max(), with target_false_negative_rate slack.
        if target_false_negative_rate <= 0.0:
            threshold = float(pos_probs.max() + 1e-6)
        else:
            cutoff = np.quantile(pos_probs, 1.0 - target_false_negative_rate)
            threshold = float(cutoff + 1e-6)

    return EarlyTerminationClassifier(
        scaler=scaler,
        model=model,
        threshold=threshold,
        feature_names=feature_names,
    )
