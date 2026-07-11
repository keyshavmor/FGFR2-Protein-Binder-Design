#!/usr/bin/env python
"""Compute interface-contact metrics from predicted FGFR/binder complexes."""
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import ensure_dirs, heavy_atom_contacts, parse_pdb_atoms, protein_atoms, project_root, read_csv, write_csv

FGFR2_FIELDS = [
    "design_id", "fgfr2_total_interface_heavy_atom_contacts", "fgfr2_interface_residue_count",
    "fgfr2_interface_pae_median", "fgfr2_interface_pae_p10", "fgfr2_interface_pae_p90",
    "fgfr2_binder_plddt_mean", "fgfr2_interface_plddt_mean", "fgfr2_clash_count",
    "fgfr2_hotspot_166_contacts", "fgfr2_hotspot_169_contacts", "fgfr2_hotspot_284_contacts",
    "fgfr2_hotspot_total_heavy_atom_contacts", "fgfr2_all_3_hotspots_contacted",
    "fgfr2_at_least_2_hotspots_contacted", "fgfr2_unique_binder_residues_contacting_hotspots",
    "fgfr2_fgf_footprint_overlap_count",
]
FGFR1_FIELDS = [
    "design_id", "fgfr1_total_interface_heavy_atom_contacts", "fgfr1_interface_residue_count",
    "fgfr1_interface_pae_median", "fgfr1_interface_pae_p10", "fgfr1_interface_pae_p90",
    "fgfr1_binder_plddt_mean", "fgfr1_interface_plddt_mean", "fgfr1_clash_count",
    "fgfr1_unique_binder_residue_contacts", "fgfr1_mapped_hotspot_like_contacts",
    "fgfr1_confident_offtarget_flag",
]


def mean_bfactor(atoms) -> str:
    """Approximate mean pLDDT from the PDB B-factor column when available."""

    values = []
    for atom in atoms:
        try:
            values.append(float(atom.line[60:66]))
        except ValueError:
            continue
    return f"{sum(values) / len(values):.3f}" if values else ""


def metrics_for_pdb(pdb_path: Path, screen: str, parsed_row: dict | None = None) -> dict:
    """Compute contacts and carry forward ColabFold confidence fields."""

    parsed_row = parsed_row or {}
    atoms = parse_pdb_atoms(pdb_path)
    target = protein_atoms(atoms, "A")
    binder = protein_atoms(atoms, "B")
    contacts = heavy_atom_contacts(target, binder, cutoff=4.0)
    interface_binder_atoms = [b for _, b, _ in contacts]
    row = {
        f"{screen}_total_interface_heavy_atom_contacts": len(contacts),
        f"{screen}_interface_residue_count": len({(t.chain, t.resi, t.icode) for t, _, _ in contacts}),
        f"{screen}_interface_pae_median": parsed_row.get("interface_pae_median", ""),
        f"{screen}_interface_pae_p10": "",
        f"{screen}_interface_pae_p90": "",
        f"{screen}_binder_plddt_mean": parsed_row.get("plddt_mean", "") or mean_bfactor(binder),
        f"{screen}_interface_plddt_mean": mean_bfactor(interface_binder_atoms),
        f"{screen}_clash_count": "",
    }
    if screen == "fgfr2":
        for resi in (166, 169, 284):
            hot_contacts = [c for c in contacts if c[0].chain == "A" and c[0].resi == resi]
            row[f"fgfr2_hotspot_{resi}_contacts"] = len(hot_contacts)
        row["fgfr2_hotspot_total_heavy_atom_contacts"] = sum(row[f"fgfr2_hotspot_{r}_contacts"] for r in (166, 169, 284))
        row["fgfr2_all_3_hotspots_contacted"] = str(all(row[f"fgfr2_hotspot_{r}_contacts"] > 0 for r in (166, 169, 284))).lower()
        row["fgfr2_at_least_2_hotspots_contacted"] = str(sum(row[f"fgfr2_hotspot_{r}_contacts"] > 0 for r in (166, 169, 284)) >= 2).lower()
        row["fgfr2_unique_binder_residues_contacting_hotspots"] = len({(b.chain, b.resi, b.icode) for t, b, _ in contacts if t.chain == "A" and t.resi in {166, 169, 284}})
        row["fgfr2_fgf_footprint_overlap_count"] = ""
    else:
        row["fgfr1_unique_binder_residue_contacts"] = len({(b.chain, b.resi, b.icode) for _, b, _ in contacts})
        row["fgfr1_mapped_hotspot_like_contacts"] = ""
        row["fgfr1_confident_offtarget_flag"] = "false"
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute interface contact metrics from predicted complexes.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--screen", choices=["fgfr2", "fgfr1"], default="fgfr2")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    parsed = root / f"results/metrics/{args.screen}_colabfold_parse.csv"
    rows = []
    for row in read_csv(parsed) if parsed.exists() else []:
        pdb = row.get("pdb_path")
        out = {"design_id": row.get("design_id", "")}
        if pdb and (root / pdb).exists():
            out.update(metrics_for_pdb(root / pdb, args.screen, row))
        rows.append(out)
    write_csv(root / f"results/metrics/{args.screen}_interface_metrics.csv", rows, fieldnames=FGFR2_FIELDS if args.screen == "fgfr2" else FGFR1_FIELDS)
    print(f"wrote {args.screen} interface metrics")


if __name__ == "__main__":
    main()
