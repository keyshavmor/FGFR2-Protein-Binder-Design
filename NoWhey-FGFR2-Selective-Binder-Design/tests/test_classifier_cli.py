from pathlib import Path

import pandas as pd
from click.testing import CliRunner

from protein_design.classifier.features import TRAJECTORY_FEATURE_NAMES
from protein_design.cli import train_classifier


def _rows_for_step(step: int, iptms: list[float]) -> list[dict]:
    rows = []
    for i, iptm in enumerate(iptms):
        row = {
            "design_id": i,
            "step": step,
            "final_iptm": iptm,
        }
        for j, name in enumerate(TRAJECTORY_FEATURE_NAMES):
            row[name] = float(i + j + step / 1000.0)
        rows.append(row)
    return rows


def test_train_classifier_uses_requested_snapshot_step(tmp_path: Path):
    traj = tmp_path / "trajectories.parquet"
    out = tmp_path / "classifier.joblib"
    # Step 0 has only failures, which would make LogisticRegression fail if the
    # command accidentally selected the modal/first step instead of step 60.
    df = pd.DataFrame(_rows_for_step(0, [0.1, 0.2]) + _rows_for_step(60, [0.9, 0.2]))
    df.to_parquet(traj, index=False)

    result = CliRunner().invoke(
        train_classifier,
        [
            "--trajectories",
            str(traj),
            "--out",
            str(out),
            "--success-iptm",
            "0.7",
            "--snapshot-step",
            "60",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "from step 60" in result.output
    assert out.exists()


def test_train_classifier_missing_snapshot_step_fails(tmp_path: Path):
    traj = tmp_path / "trajectories.parquet"
    df = pd.DataFrame(_rows_for_step(0, [0.9, 0.2]))
    df.to_parquet(traj, index=False)

    result = CliRunner().invoke(
        train_classifier,
        ["--trajectories", str(traj), "--snapshot-step", "60"],
    )

    assert result.exit_code != 0
    assert "no rows found for --snapshot-step 60" in result.output
