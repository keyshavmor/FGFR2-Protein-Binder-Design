#!/usr/bin/env python
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import ensure_dirs, parse_pdb_atoms, project_root, read_csv, residue_sequence, write_csv, write_fasta


def num(row: dict, key: str, default: float = 0.0) -> float:
    try:
        value = row.get(key, "")
        return default if value == "" else float(value)
    except ValueError:
        return default


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare FGFR1 negative counter-screen FASTA and rejection tables.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--fgfr1-score-budget", type=int, default=100)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    rows = read_csv(root / "results/metrics/fgfr2_interface_metrics_with_ipsae.csv") if (root / "results/metrics/fgfr2_interface_metrics_with_ipsae.csv").exists() else []
    rows = rows[: args.fgfr1_score_budget]
    fgfr1_seq = residue_sequence(parse_pdb_atoms(root / "results/prepared/fgfr1_1evt_receptor_clean.pdb"), "A")
    seq_rows = read_csv(root / "results/prefilter/candidates_for_fgfr2_colabfold.csv") if (root / "results/prefilter/candidates_for_fgfr2_colabfold.csv").exists() else []
    seq_by_id = {r["design_id"]: r.get("sequence", "") for r in seq_rows}
    records = [(f"{r.get('design_id')}_fgfr1", f"{fgfr1_seq}:{seq_by_id.get(r.get('design_id'), '')}") for r in rows if seq_by_id.get(r.get("design_id"))]
    write_fasta(root / "results/colabfold_fgfr1/candidates_for_fgfr1_colabfold_paired.fasta", records)
    rejected = []
    for row in read_csv(root / "results/metrics/fgfr1_interface_metrics_with_ipsae.csv") if (root / "results/metrics/fgfr1_interface_metrics_with_ipsae.csv").exists() else []:
        ipsae = num(row, "fgfr1_ipsae_official", num(row, "fgfr1_ipsae_fallback", 0.0))
        contacts = num(row, "fgfr1_total_interface_heavy_atom_contacts", 0.0)
        pae = num(row, "fgfr1_interface_pae_median", 99.0)
        reject = ipsae >= 0.25 or contacts >= 20 or (contacts >= 8 and pae <= 10.0)
        row["fgfr1_confident_offtarget_flag"] = str(reject).lower()
        if reject:
            rejected.append(row)
    write_csv(root / "results/metrics/rejected_fgfr1_offtargets.csv", rejected)
    print(f"wrote {len(records)} FGFR1 counter-screen FASTA records")


if __name__ == "__main__":
    main()
