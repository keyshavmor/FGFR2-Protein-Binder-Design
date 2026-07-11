#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_utils import ensure_dirs, project_root, read_csv


def count(path: Path) -> int:
    return len(read_csv(path)) if path.exists() else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Create final run report.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--command", default="")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    status = {}
    status_path = root / "results/setup/external_tools_status.json"
    if status_path.exists():
        status = json.loads(status_path.read_text())
    report = root / "results/wetlab_packet/final_report.md"
    with report.open("w") as handle:
        handle.write("# NoWhey Final Report\n\n")
        handle.write("These are computational candidates. No computational score guarantees binding or selectivity. Wet-lab validation against FGFR2 and FGFR1 is mandatory.\n\n")
        handle.write("## Run Summary\n\n")
        handle.write(f"- Generated backbones detected: {len(list((root / 'results/rfdiffusion_backbones').glob('*.pdb')))}\n")
        handle.write(f"- Generated sequences passing prefilter: {count(root / 'results/prefilter/candidates_for_fgfr2_colabfold.csv')}\n")
        handle.write(f"- FGFR2-scored candidates: {count(root / 'results/metrics/fgfr2_interface_metrics_with_ipsae.csv')}\n")
        handle.write(f"- FGFR1-counter-screened candidates: {count(root / 'results/metrics/fgfr1_interface_metrics_with_ipsae.csv')}\n")
        handle.write(f"- Ranked candidates: {count(root / 'results/ranked/all_designs_scored.csv')}\n")
        handle.write(f"- Top-50 rows: {count(root / 'results/wetlab_packet/top_50_summary.csv')}\n")
        handle.write("\n## External Tool Status\n\n")
        for tool in status.get("tools", []):
            handle.write(f"- {tool.get('tool')}: {tool.get('status')}\n")
        handle.write("\n## Reproduce\n\n")
        handle.write(f"`{args.command}`\n")
    print("Pipeline completed.")
    print("Top-50 FASTA: results/wetlab_packet/top_50_for_submission.fasta")
    print("Top-50 summary: results/wetlab_packet/top_50_human_readable.md")
    print("Top-50 CSV: results/wetlab_packet/top_50_summary.csv")
    print("PyMOL viewer: results/wetlab_packet/pymol/view_all_top50.pml")
    print("Full metrics: results/ranked/all_designs_scored.csv")
    print("Rejected FGFR1 off-targets: results/metrics/rejected_fgfr1_offtargets.csv")


if __name__ == "__main__":
    main()

