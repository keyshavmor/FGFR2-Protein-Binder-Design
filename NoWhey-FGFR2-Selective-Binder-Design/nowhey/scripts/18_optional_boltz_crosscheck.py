#!/usr/bin/env python
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import ensure_dirs, project_root, write_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional Boltz-2 cross-check for finalists.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    (root / "results/boltz").mkdir(parents=True, exist_ok=True)
    if not args.run:
        (root / "results/boltz/BOLTZ_SKIPPED.md").write_text("# Boltz-2 Skipped\n\nThis optional cross-check is disabled by default and does not override ipSAE/PAE/contact hard filters.\n")
        write_csv(root / "results/boltz/boltz_crosscheck_scores.csv", [])
        print("Boltz optional stage skipped")
        return
    raise SystemExit("Boltz execution requested; install `boltz[cuda]` in envs/boltz first.")


if __name__ == "__main__":
    main()
