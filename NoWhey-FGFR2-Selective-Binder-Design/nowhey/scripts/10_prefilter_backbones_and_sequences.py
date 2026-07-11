#!/usr/bin/env python
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import assess_peptide_sequence, ensure_dirs, project_root, read_csv, write_csv, write_fasta

PREFILTER_FIELDS = [
    "design_id", "backbone_id", "sequence", "length", "hydrophobic_run", "net_charge",
    "prefilter_pass", "cys_count", "gly_fraction", "pro_fraction", "aromatic_fraction",
    "charged_fraction", "max_repeat_run", "peptide_filter_pass",
    "peptide_filter_reasons", "peptide_filter_warnings", "suggested_construct",
]


def truthy(value: str) -> bool:
    return str(value).lower() in {"true", "1", "yes"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Select candidates for FGFR2 ColabFold scoring.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--fgfr2-score-budget", type=int, default=250)
    parser.add_argument("--mode", default="sprint")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    seq_path = root / "results/prefilter/sequence_prefilter_scores.csv"
    rows = read_csv(seq_path) if seq_path.exists() else []
    keep = []
    assessed = []
    for row in rows:
        seq = row.get("sequence", "")
        qc = assess_peptide_sequence(seq)
        row.update({k: v for k, v in qc.items() if k != "sequence"})
        row["sequence"] = qc["sequence"]
        row["prefilter_pass"] = qc["peptide_filter_pass"]
        assessed.append(row)
        if qc["peptide_filter_pass"] == "true" and qc["sequence"]:
            row["prefilter_pass"] = "true"
            keep.append(row)
    keep = keep[: args.fgfr2_score_budget]
    write_csv(root / "results/prefilter/sequence_prefilter_scores.csv", assessed, fieldnames=PREFILTER_FIELDS)
    write_csv(root / "results/prefilter/candidates_for_fgfr2_colabfold.csv", keep, fieldnames=PREFILTER_FIELDS)
    write_fasta(root / "results/prefilter/candidates_for_fgfr2_colabfold.fasta", [(r["design_id"], r["sequence"]) for r in keep])
    print(f"selected {len(keep)} candidates for FGFR2 ColabFold")


if __name__ == "__main__":
    main()
