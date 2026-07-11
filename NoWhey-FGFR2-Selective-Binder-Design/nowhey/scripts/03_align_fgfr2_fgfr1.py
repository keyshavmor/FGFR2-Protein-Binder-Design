#!/usr/bin/env python
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np

from pipeline_utils import (
    RESIDUE_CLASS,
    ca_atom,
    ensure_dirs,
    executable_exists,
    parse_pdb_atoms,
    protein_atoms,
    project_root,
    residues,
    rel,
    write_csv,
    write_pdb,
)


def ordered_ca_residues(atoms: list) -> list[tuple[tuple[str, int, str], list]]:
    out = []
    for key, res_atoms in sorted(residues(atoms).items(), key=lambda item: (item[0][0], item[0][1], item[0][2])):
        if ca_atom(res_atoms) is not None:
            out.append((key, res_atoms))
    return out


def kabsch(mobile: np.ndarray, target: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mob_centroid = mobile.mean(axis=0)
    tar_centroid = target.mean(axis=0)
    mob = mobile - mob_centroid
    tar = target - tar_centroid
    cov = mob.T @ tar
    v, _, wt = np.linalg.svd(cov)
    d = np.sign(np.linalg.det(v @ wt))
    rot = v @ np.diag([1.0, 1.0, d]) @ wt
    trans = tar_centroid - mob_centroid @ rot
    return rot, trans


def main() -> None:
    parser = argparse.ArgumentParser(description="Map FGFR2 residues to structurally equivalent FGFR1 residues.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--fgfr2", default="results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb")
    parser.add_argument("--fgfr1", default="results/prepared/fgfr1_1evt_receptor_clean.pdb")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)

    fgfr2 = protein_atoms(parse_pdb_atoms(root / args.fgfr2))
    fgfr1 = protein_atoms(parse_pdb_atoms(root / args.fgfr1))
    fgfr2_res = ordered_ca_residues(fgfr2)
    fgfr1_res = ordered_ca_residues(fgfr1)
    n = min(len(fgfr2_res), len(fgfr1_res))
    if n < 20:
        raise SystemExit("Too few CA residues for FGFR2/FGFR1 alignment")

    target_coords = np.array([ca_atom(res_atoms).coord for _, res_atoms in fgfr2_res[:n]], dtype=float)
    mobile_coords = np.array([ca_atom(res_atoms).coord for _, res_atoms in fgfr1_res[:n]], dtype=float)
    rot, trans = kabsch(mobile_coords, target_coords)
    moved_fgfr1 = []
    for atom in fgfr1:
        xyz = np.array(atom.coord, dtype=float) @ rot + trans
        moved_fgfr1.append(atom.moved(float(xyz[0]), float(xyz[1]), float(xyz[2])))

    rows = []
    moved_res = ordered_ca_residues(moved_fgfr1)
    for (f2_key, f2_atoms), (f1_key, f1_atoms) in zip(fgfr2_res[:n], moved_res[:n]):
        f2_ca = ca_atom(f2_atoms)
        f1_ca = ca_atom(f1_atoms)
        f2_resn = f2_atoms[0].resn
        f1_resn = f1_atoms[0].resn
        rows.append({
            "fgfr2_chain": f2_key[0],
            "fgfr2_resi": f2_key[1],
            "fgfr2_resn": f2_resn,
            "fgfr1_chain": f1_key[0],
            "fgfr1_resi": f1_key[1],
            "fgfr1_resn": f1_resn,
            "ca_distance_after_alignment": round(float(np.linalg.norm(np.array(f2_ca.coord) - np.array(f1_ca.coord))), 3),
            "same_residue_name": str(f2_resn == f1_resn).lower(),
            "similar_residue_class": str(RESIDUE_CLASS.get(f2_resn) == RESIDUE_CLASS.get(f1_resn)).lower(),
        })

    outdir = root / "results/hotspot_discovery"
    write_csv(outdir / "fgfr2_to_fgfr1_residue_map.csv", rows)
    aligned = outdir / "fgfr2_fgfr1_aligned.pdb"
    write_pdb(aligned, fgfr2 + moved_fgfr1)
    report = outdir / "fgfr2_fgfr1_alignment_report.md"
    with report.open("w") as handle:
        handle.write("# FGFR2/FGFR1 Alignment Report\n\n")
        handle.write(f"- Method used: fallback Bio.PDB-style CA Kabsch superposition in NumPy\n")
        handle.write(f"- Matched CA residue pairs: {n}\n")
        handle.write(f"- Output map: `results/hotspot_discovery/fgfr2_to_fgfr1_residue_map.csv`\n")
        handle.write(f"- Aligned PDB: `{rel(aligned, root)}`\n")
        if executable_exists("pymol"):
            handle.write("- PyMOL was available, but the deterministic fallback was used for reproducibility.\n")
        if executable_exists("TM-align"):
            handle.write("- TM-align was available, but the deterministic fallback was used for reproducibility.\n")
    print("wrote FGFR2/FGFR1 alignment outputs")


if __name__ == "__main__":
    main()

