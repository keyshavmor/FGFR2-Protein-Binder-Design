#!/usr/bin/env python
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from pipeline_utils import (
    ca_atom,
    chain_residue_counts,
    choose_receptor_chain,
    ensure_dirs,
    find_residue,
    heavy_atom_contacts,
    min_distance,
    parse_pdb_atoms,
    protein_atoms,
    project_root,
    rel,
    residue_sequence,
    residues,
    write_csv,
    write_json,
    write_pdb,
)

HOTSPOTS = [
    {"chain": "A", "resi": 166, "resn": "LEU", "label": "A166"},
    {"chain": "A", "resi": 169, "resn": "VAL", "label": "A169"},
    {"chain": "A", "resi": 284, "resn": "ALA", "label": "A284"},
]


def clean_outputs(root: Path, atoms: list, receptor_chain: str, prefix: str) -> dict:
    out = root / "results/prepared"
    protein = protein_atoms(atoms)
    receptor = protein_atoms(atoms, receptor_chain)
    full_path = out / f"{prefix}_full_clean.pdb"
    receptor_path = out / f"{prefix}_receptor_clean.pdb"
    write_pdb(full_path, protein)
    write_pdb(receptor_path, receptor)
    payload = {
        "full_clean": rel(full_path, root),
        "receptor_clean": rel(receptor_path, root),
        "receptor_chain": receptor_chain,
        "chain_residue_counts": chain_residue_counts(atoms),
        "receptor_sequence": residue_sequence(atoms, receptor_chain),
        "receptor_sequence_length": len(residue_sequence(atoms, receptor_chain)),
    }
    if receptor_chain == "A" and prefix.startswith("fgfr2"):
        chain_path = out / "fgfr2_1djs_receptor_chainA_clean.pdb"
        write_pdb(chain_path, receptor)
        payload["receptor_chainA_clean"] = rel(chain_path, root)
    return payload


def write_hotspot_crops(root: Path, receptor_atoms: list) -> dict:
    hot_atoms = []
    for hot in HOTSPOTS:
        hot_atoms.extend(find_residue(receptor_atoms, hot["chain"], hot["resi"], hot["resn"]))
    groups = residues(receptor_atoms)
    crops = {}
    for radius in (18.0, 24.0):
        selected = [key for key, res_atoms in groups.items() if min_distance(res_atoms, hot_atoms) <= radius]
        out = root / "results/prepared" / f"fgfr2_1djs_hotspot_crop_{int(radius)}A.pdb"
        write_pdb(out, [atom for key in selected for atom in groups[key]])
        crops[f"crop_{int(radius)}A"] = {
            "path": rel(out, root),
            "residue_count": len(selected),
            "residue_range": [min(k[1] for k in selected), max(k[1] for k in selected)] if selected else None,
        }
    return crops


def footprint_rows(atoms: list, receptor_chain: str, label: str) -> list[dict]:
    receptor = protein_atoms(atoms, receptor_chain)
    ligand = [a for a in protein_atoms(atoms) if a.chain != receptor_chain]
    rows = []
    if not ligand:
        return rows
    groups = residues(receptor)
    for key, res_atoms in sorted(groups.items(), key=lambda item: (item[0][0], item[0][1], item[0][2])):
        d = min_distance(res_atoms, ligand)
        contacts4 = heavy_atom_contacts(res_atoms, ligand, cutoff=4.0)
        contacts6 = heavy_atom_contacts(res_atoms, ligand, cutoff=6.0)
        if contacts6:
            rows.append({
                "receptor": label,
                "chain": key[0],
                "resi": key[1],
                "resn": res_atoms[0].resn,
                "min_distance_to_ligand": round(d, 3),
                "contacts_4A": len(contacts4),
                "contacts_6A": len(contacts6),
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare FGFR2 and FGFR1 receptor structures.")
    parser.add_argument("--receptors-dir", required=True)
    parser.add_argument("--fgfr2-pdb", default="1DJS.pdb")
    parser.add_argument("--fgfr1-pdb", default="1EVT.pdb")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)

    receptors_dir = Path(args.receptors_dir).resolve()
    fgfr2_path = receptors_dir / args.fgfr2_pdb
    fgfr1_path = receptors_dir / args.fgfr1_pdb
    if not fgfr2_path.exists():
        raise SystemExit(f"Missing FGFR2 target receptor: {fgfr2_path}")
    if not fgfr1_path.exists():
        raise SystemExit(f"Missing FGFR1 counter-screen receptor: {fgfr1_path}")

    data_receptors = root / "data/receptors"
    data_receptors.mkdir(parents=True, exist_ok=True)
    shutil.copy2(fgfr2_path, data_receptors / args.fgfr2_pdb)
    shutil.copy2(fgfr1_path, data_receptors / args.fgfr1_pdb)

    fgfr2_atoms = parse_pdb_atoms(fgfr2_path)
    fgfr1_atoms = parse_pdb_atoms(fgfr1_path)
    fgfr2_chain = choose_receptor_chain(fgfr2_atoms, "A")
    fgfr1_chain = choose_receptor_chain(fgfr1_atoms, "A")
    fgfr2_receptor = protein_atoms(fgfr2_atoms, fgfr2_chain)

    for hot in HOTSPOTS:
        found = find_residue(fgfr2_receptor, hot["chain"], hot["resi"], hot["resn"])
        if ca_atom(found) is None:
            raise SystemExit(f"Hotspot {hot['label']} exists but has no CA atom")

    report = {
        "fgfr2": clean_outputs(root, fgfr2_atoms, fgfr2_chain, "fgfr2_1djs"),
        "fgfr1": clean_outputs(root, fgfr1_atoms, fgfr1_chain, "fgfr1_1evt"),
        "hotspots_validated": HOTSPOTS,
        "hotspot_crops": write_hotspot_crops(root, fgfr2_receptor),
    }
    fgfr2_fp = footprint_rows(fgfr2_atoms, fgfr2_chain, "fgfr2")
    fgfr1_fp = footprint_rows(fgfr1_atoms, fgfr1_chain, "fgfr1")
    write_csv(root / "results/hotspot_discovery/fgfr2_fgf_footprint.csv", fgfr2_fp)
    write_csv(root / "results/hotspot_discovery/fgfr1_fgf_footprint.csv", fgfr1_fp)
    write_json(root / "results/prepared/receptor_preparation_report.json", report)
    md = root / "results/prepared/receptor_preparation_report.md"
    with md.open("w") as handle:
        handle.write("# Receptor Preparation Report\n\n")
        handle.write(f"- FGFR2 input: `{fgfr2_path}`\n")
        handle.write(f"- FGFR2 receptor chain: `{fgfr2_chain}`\n")
        handle.write(f"- FGFR1 input: `{fgfr1_path}`\n")
        handle.write(f"- FGFR1 receptor chain: `{fgfr1_chain}`\n")
        handle.write("- Manual hotspots validated: A166 LEU, A169 VAL, A284 ALA\n")
        handle.write(f"- FGFR2 FGF-footprint residues within 6 A: {len(fgfr2_fp)}\n")
        handle.write(f"- FGFR1 FGF-footprint residues within 6 A: {len(fgfr1_fp)}\n")
    print("wrote receptor preparation outputs")


if __name__ == "__main__":
    main()

