#!/usr/bin/env python
from __future__ import annotations

from pathlib import Path
import argparse

from pipeline_utils import ensure_dirs, project_root, write_csv, write_fasta


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional CARBonAra sequence diversification.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    if not args.run:
        (root / "results/carbonara_sequences/CARBONARA_SKIPPED.md").write_text("# CARBonAra Skipped\n\nThis optional stage is disabled by default.\n")
        write_fasta(root / "results/carbonara_sequences/carbonara_sequences.fasta", [])
        write_csv(root / "results/carbonara_sequences/carbonara_sequence_scores.csv", [])
        print("CARBonAra optional stage skipped")
        return
    raise SystemExit("CARBonAra execution requested, but this wrapper requires local external/CARBonAra setup first.")


if __name__ == "__main__":
    main()

