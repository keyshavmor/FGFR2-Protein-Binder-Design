#!/usr/bin/env python
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import ensure_dirs, parse_pdb_atoms, project_root, read_csv, residue_sequence, write_fasta


def main() -> None:
    parser = argparse.ArgumentParser(description="Create paired FASTAs for FGFR2 ColabFold scoring.")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    target_seq = residue_sequence(parse_pdb_atoms(root / "results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb"), "A")
    rows = read_csv(root / "results/prefilter/candidates_for_fgfr2_colabfold.csv") if (root / "results/prefilter/candidates_for_fgfr2_colabfold.csv").exists() else []
    records = [(f"{row['design_id']}_fgfr2", f"{target_seq}:{row['sequence']}") for row in rows]
    write_fasta(root / "results/prefilter/candidates_for_fgfr2_colabfold_paired.fasta", records)
    print(f"wrote {len(records)} paired FGFR2 FASTA records")


if __name__ == "__main__":
    main()

