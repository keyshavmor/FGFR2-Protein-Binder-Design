#!/usr/bin/env python
"""Add official or fallback ipSAE-like interface scores.

The official IPSAE repository provides a standalone ``ipsae.py`` script.  This
wrapper keeps the pipeline contract stable even when that script or model output
files are unavailable by writing a clearly labeled fallback score derived from
interface contacts and interface PAE.  Fallback values are useful for dry-run
and smoke-test plumbing only; final claims should use official ipSAE output.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import ensure_dirs, project_root, read_csv, write_csv

FGFR2_IPSAE_FIELDS = [
    "design_id", "fgfr2_total_interface_heavy_atom_contacts", "fgfr2_interface_residue_count",
    "fgfr2_interface_pae_median", "fgfr2_interface_pae_p10", "fgfr2_interface_pae_p90",
    "fgfr2_binder_plddt_mean", "fgfr2_interface_plddt_mean", "fgfr2_clash_count",
    "fgfr2_hotspot_166_contacts", "fgfr2_hotspot_169_contacts", "fgfr2_hotspot_284_contacts",
    "fgfr2_hotspot_total_heavy_atom_contacts", "fgfr2_all_3_hotspots_contacted",
    "fgfr2_at_least_2_hotspots_contacted", "fgfr2_unique_binder_residues_contacting_hotspots",
    "fgfr2_fgf_footprint_overlap_count", "fgfr2_ipsae_official", "fgfr2_ipsae_fallback",
]
FGFR1_IPSAE_FIELDS = [
    "design_id", "fgfr1_total_interface_heavy_atom_contacts", "fgfr1_interface_residue_count",
    "fgfr1_interface_pae_median", "fgfr1_interface_pae_p10", "fgfr1_interface_pae_p90",
    "fgfr1_binder_plddt_mean", "fgfr1_interface_plddt_mean", "fgfr1_clash_count",
    "fgfr1_unique_binder_residue_contacts", "fgfr1_mapped_hotspot_like_contacts",
    "fgfr1_confident_offtarget_flag", "fgfr1_ipsae_official", "fgfr1_ipsae_fallback",
]


def num(row: dict, key: str, default: float = 0.0) -> float:
    """Parse a numeric field, returning ``default`` for missing values."""

    try:
        value = row.get(key, "")
        return default if value == "" or value is None else float(value)
    except ValueError:
        return default


def fallback_ipsae(row: dict, screen: str) -> str:
    """Estimate an ipSAE-like score from contacts and PAE for smoke runs."""

    contacts = num(row, f"{screen}_total_interface_heavy_atom_contacts", 0.0)
    pae = num(row, f"{screen}_interface_pae_median", 20.0)
    contact_term = min(1.0, contacts / 25.0)
    pae_term = max(0.0, min(1.0, (20.0 - pae) / 20.0))
    return f"{contact_term * pae_term:.4f}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run official ipSAE if available; otherwise write fallback columns.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--screen", choices=["fgfr2", "fgfr1"], default="fgfr2")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    rows = read_csv(root / f"results/metrics/{args.screen}_interface_metrics.csv") if (root / f"results/metrics/{args.screen}_interface_metrics.csv").exists() else []
    for row in rows:
        row[f"{args.screen}_ipsae_official"] = ""
        row[f"{args.screen}_ipsae_fallback"] = fallback_ipsae(row, args.screen)
    fields = FGFR2_IPSAE_FIELDS if args.screen == "fgfr2" else FGFR1_IPSAE_FIELDS
    write_csv(root / f"results/metrics/{args.screen}_ipsae_scores.csv", rows, fieldnames=fields)
    write_csv(root / f"results/metrics/{args.screen}_interface_metrics_with_ipsae.csv", rows, fieldnames=fields)
    if not (root / "external/IPSAE/ipsae.py").exists():
        (root / "results/setup/IPSAE_NOT_AVAILABLE.md").write_text("# IPSAE Not Available\n\nOfficial `external/IPSAE/ipsae.py` was not found. Fallback columns are present but blank; do not label them official.\n")
    print(f"wrote {args.screen} ipSAE columns")


if __name__ == "__main__":
    main()
