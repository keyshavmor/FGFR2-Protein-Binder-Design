#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_utils import (
    RESIDUE_CLASS,
    ca_atom,
    clamp,
    distance,
    ensure_dirs,
    exposure_score,
    min_distance,
    parse_pdb_atoms,
    protein_atoms,
    project_root,
    read_csv,
    residue_centroid,
    residues,
    write_csv,
    write_json,
)

MANUAL = [("A", 166, "LEU", "A166"), ("A", 169, "VAL", "A169"), ("A", 284, "ALA", "A284")]


def footprint_set(path: Path) -> set[tuple[str, int]]:
    if not path.exists():
        return set()
    out = set()
    for row in read_csv(path):
        try:
            if int(row.get("contacts_6A") or 0) > 0:
                out.add((row["chain"], int(row["resi"])))
        except (ValueError, KeyError):
            continue
    return out


def write_recommended_yaml(path: Path, hotspots: list[str], expanded: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        handle.write("default_hotspots:\n")
        for item in hotspots:
            handle.write(f"  - {item}\n")
        handle.write("expanded_hotspots:\n")
        for item in expanded:
            handle.write(f"  - {item}\n")
        handle.write("rfdiffusion_hotspot_res: [")
        handle.write(",".join(expanded[:6]))
        handle.write("]\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Discover selective FGFR2 hotspot patches versus FGFR1.")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    fgfr2_atoms = protein_atoms(parse_pdb_atoms(root / "results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb"))
    fgfr2_res = residues(fgfr2_atoms)
    manual_atoms = []
    manual_centers = []
    for chain, resi, resn, _ in MANUAL:
        atoms = fgfr2_res[(chain, resi, "")]
        manual_atoms.extend(atoms)
        ca = ca_atom(atoms)
        manual_centers.append(ca.coord if ca else residue_centroid(atoms))

    mapping = {(row["fgfr2_chain"], int(row["fgfr2_resi"])): row for row in read_csv(root / "results/hotspot_discovery/fgfr2_to_fgfr1_residue_map.csv")}
    fgfr2_fp = footprint_set(root / "results/hotspot_discovery/fgfr2_fgf_footprint.csv")
    fgfr1_fp = footprint_set(root / "results/hotspot_discovery/fgfr1_fgf_footprint.csv")
    pesto_available = (root / "external/PeSTo_Inference").exists()

    rows = []
    centers: dict[str, tuple[float, float, float]] = {}
    for key, res_atoms in sorted(fgfr2_res.items(), key=lambda item: (item[0][0], item[0][1], item[0][2])):
        chain, resi, _ = key
        resn = res_atoms[0].resn
        center = ca_atom(res_atoms).coord if ca_atom(res_atoms) else residue_centroid(res_atoms)
        centers[f"{chain}{resi}"] = center
        min_hot = min(distance(center, m) for m in manual_centers)
        prox = clamp((18.0 - min_hot) / 18.0)
        exposure = exposure_score(res_atoms, fgfr2_res)
        fgfr2_foot = 1.0 if (chain, resi) in fgfr2_fp else 0.0
        neighbor_scores = []
        for other_key, other_atoms in fgfr2_res.items():
            other_ca = ca_atom(other_atoms)
            other_center = other_ca.coord if other_ca else residue_centroid(other_atoms)
            if distance(center, other_center) <= 10.0:
                neighbor_scores.append(1.0 if (other_key[0], other_key[1]) in fgfr2_fp else 0.25)
        coherence = sum(neighbor_scores) / max(1, len(neighbor_scores))
        mapped = mapping.get((chain, resi), {})
        fgfr1_chain = mapped.get("fgfr1_chain", "")
        fgfr1_resi = int(mapped.get("fgfr1_resi") or 0)
        fgfr1_resn = mapped.get("fgfr1_resn", "")
        fgfr1_foot = 1.0 if (fgfr1_chain, fgfr1_resi) in fgfr1_fp else 0.0
        chem_same = 1.0 if RESIDUE_CLASS.get(resn) == RESIDUE_CLASS.get(fgfr1_resn) else 0.0
        if pesto_available:
            fgfr2_pesto = 0.0
            fgfr1_pesto = 0.0
            score = (0.30 * fgfr2_pesto + 0.20 * exposure + 0.20 * fgfr2_foot + 0.15 * prox + 0.15 * coherence - 0.30 * fgfr1_pesto - 0.25 * fgfr1_foot - 0.20 * chem_same)
        else:
            fgfr2_pesto = ""
            fgfr1_pesto = ""
            score = (0.35 * exposure + 0.30 * fgfr2_foot + 0.20 * prox + 0.15 * coherence - 0.30 * fgfr1_foot - 0.20 * chem_same)
        rows.append({
            "chain": chain,
            "resi": resi,
            "resn": resn,
            "label": f"{chain}{resi}",
            "fgfr2_pesto_interface_probability": fgfr2_pesto,
            "fgfr2_surface_exposure_score": round(exposure, 4),
            "fgfr2_fgf_footprint_score": fgfr2_foot,
            "distance_to_manual_hotspots": round(min_hot, 3),
            "proximity_to_manual_hotspots_score": round(prox, 4),
            "local_patch_coherence_score": round(coherence, 4),
            "mapped_fgfr1_chain": fgfr1_chain,
            "mapped_fgfr1_resi": fgfr1_resi,
            "mapped_fgfr1_resn": fgfr1_resn,
            "mapped_fgfr1_pesto_interface_probability": fgfr1_pesto,
            "mapped_fgfr1_fgf_footprint_score": fgfr1_foot,
            "fgfr1_chemical_similarity_penalty": chem_same,
            "selective_hotspot_score": round(score, 4),
        })

    ranked = sorted(rows, key=lambda r: float(r["selective_hotspot_score"]), reverse=True)
    top_near_manual = [r for r in ranked if float(r["distance_to_manual_hotspots"]) <= 12.0]
    expanded = ["A166", "A169", "A284"]
    for row in top_near_manual:
        label = row["label"]
        if label not in expanded:
            expanded.append(label)
        if len(expanded) >= 6:
            break

    patch_rows = [{
        "patch_id": "patch_001",
        "hotspots": ",".join(expanded),
        "manual_hotspots_included": ",".join([h for h in expanded if h in {"A166", "A169", "A284"}]),
        "residue_count": len(top_near_manual[:12]),
        "mean_selective_hotspot_score": round(sum(float(r["selective_hotspot_score"]) for r in top_near_manual[:12]) / max(1, len(top_near_manual[:12])), 4),
        "recommended_for_rfdiffusion": "true",
    }]
    outdir = root / "results/hotspot_discovery"
    write_csv(outdir / "fgfr2_selective_residue_scores.csv", rows)
    write_csv(outdir / "fgfr2_selective_patches.csv", patch_rows)
    write_json(outdir / "recommended_hotspots.json", {"default_hotspots": ["A166", "A169", "A284"], "expanded_hotspots": expanded, "pesto_available": pesto_available})
    write_recommended_yaml(outdir / "recommended_hotspots.yaml", ["A166", "A169", "A284"], expanded)
    write_recommended_yaml(root / "configs/rfdiffusion_hotspots_from_discovery.yaml", ["A166", "A169", "A284"], expanded)
    report = outdir / "hotspot_discovery_report.md"
    with report.open("w") as handle:
        handle.write("# Selective Hotspot Discovery Report\n\n")
        handle.write(f"- PeSTo available: `{str(pesto_available).lower()}`\n")
        handle.write("- Default RFdiffusion hotspots: `A166,A169,A284`\n")
        handle.write(f"- Expanded RFdiffusion hotspots: `{','.join(expanded[:6])}`\n")
        handle.write("- Scoring used geometric exposure, FGFR2 FGF-footprint overlap, proximity to manual hotspots, local patch coherence, mapped FGFR1 footprint penalty, and mapped chemical-similarity penalty.\n")
    print("wrote selective hotspot discovery outputs")


if __name__ == "__main__":
    main()

