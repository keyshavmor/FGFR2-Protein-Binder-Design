#!/usr/bin/env python
from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="Estimate 24 GB sequential runtime from scoring budgets.")
    parser.add_argument("--backbones", type=int, default=200)
    parser.add_argument("--mpnn-seqs-per-backbone", type=int, default=4)
    parser.add_argument("--fgfr2-budget", type=int, default=250)
    parser.add_argument("--fgfr1-budget", type=int, default=100)
    args = parser.parse_args()
    raw = args.backbones * args.mpnn_seqs_per_backbone
    low = args.backbones * 0.5 + raw / 100 * 1 + (args.fgfr2_budget + args.fgfr1_budget) * 1.0
    high = args.backbones * 2.0 + raw / 100 * 5 + (args.fgfr2_budget + args.fgfr1_budget) * 4.0
    print(f"Raw sequences: {raw}")
    print(f"Estimated sequential wall time on a 24 GB GPU: {low / 60:.1f}-{high / 60:.1f} h")


if __name__ == "__main__":
    main()

