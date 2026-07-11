#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(path: Path) -> None:
    if not path.exists() or path.stat().st_size == 0:
        raise SystemExit(f"Missing or empty required artifact: {path.relative_to(ROOT)}")


def require_exists(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"Missing required artifact: {path.relative_to(ROOT)}")


def read_csv(path: Path) -> list[dict]:
    require(path)
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def require_columns(path: Path, columns: set[str]) -> list[dict]:
    rows = read_csv(path)
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        missing = columns - set(reader.fieldnames or [])
    if missing:
        raise SystemExit(f"{path.relative_to(ROOT)} missing columns: {sorted(missing)}")
    return rows


def main() -> None:
    prep = json.loads((ROOT / "results/prepared/receptor_preparation_report.json").read_text())
    for key in ["fgfr2", "fgfr1", "hotspots_validated", "hotspot_crops"]:
        if key not in prep:
            raise SystemExit(f"receptor_preparation_report.json missing {key}")
    if prep["fgfr2"]["receptor_chain"] != "A":
        raise SystemExit("FGFR2 receptor chain is not A")

    require_columns(
        ROOT / "results/hotspot_discovery/fgfr2_to_fgfr1_residue_map.csv",
        {"fgfr2_chain", "fgfr2_resi", "fgfr1_chain", "fgfr1_resi", "ca_distance_after_alignment"},
    )
    require_columns(
        ROOT / "results/hotspot_discovery/fgfr2_selective_residue_scores.csv",
        {"chain", "resi", "resn", "selective_hotspot_score"},
    )
    hotspots = json.loads((ROOT / "results/hotspot_discovery/recommended_hotspots.json").read_text())
    expanded = hotspots.get("expanded_hotspots", [])
    if not {"A166", "A169", "A284"}.issubset(set(expanded)):
        raise SystemExit("recommended_hotspots.json does not include all manual hotspots")

    manifest = json.loads((ROOT / "results/rfdiffusion_backbones/rfdiffusion_command_manifest.json").read_text())
    for key in ["command", "crop", "hotspots", "binder_length_range", "target_residue_segments", "checkpoint_found"]:
        if key not in manifest:
            raise SystemExit(f"rfdiffusion_command_manifest.json missing {key}")
    if "${PYTHON_BIN}" not in manifest["command"]:
        raise SystemExit("RFdiffusion command does not use the stage-selected Python")
    if manifest["binder_length_range"] != [10, 50]:
        raise SystemExit(f"RFdiffusion binder length must be exactly [10, 50]: {manifest['binder_length_range']}")
    if "10-50" not in manifest["command"]:
        raise SystemExit(f"RFdiffusion command does not use 10-50 inhibitor length bounds: {manifest['command']}")
    if "55-90" in manifest["command"] or "45-90" in manifest["command"] or "45-50" in manifest["command"]:
        raise SystemExit(f"RFdiffusion command uses stale peptide length bounds: {manifest['command']}")
    if "A154-355/0" in manifest["command"]:
        raise SystemExit(f"RFdiffusion command assumes a continuous FGFR2 crop despite PDB residue gaps: {manifest['command']}")
    if len(manifest["target_residue_segments"]) < 2:
        raise SystemExit(f"RFdiffusion manifest should preserve discontinuous FGFR2 crop segments: {manifest['target_residue_segments']}")
    require(ROOT / manifest["crop"])
    require(ROOT / "results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh")

    require_columns(
        ROOT / "results/prefilter/backbone_geometry_scores.csv",
        {"backbone_id", "pdb_path", "geometry_prefilter_pass"},
    )
    require_columns(
        ROOT / "results/prefilter/sequence_prefilter_scores.csv",
        {"design_id", "sequence", "peptide_filter_pass", "peptide_filter_reasons"},
    )
    require_exists(ROOT / "results/prefilter/candidates_for_fgfr2_colabfold.fasta")
    require_exists(ROOT / "results/prefilter/candidates_for_fgfr2_colabfold_paired.fasta")

    for screen in ["fgfr2", "fgfr1"]:
        require_columns(ROOT / f"results/metrics/{screen}_colabfold_parse.csv", {"design_id", "screen"})
        require_columns(ROOT / f"results/metrics/{screen}_interface_metrics.csv", {"design_id"})
        require_columns(ROOT / f"results/metrics/{screen}_interface_metrics_with_ipsae.csv", {"design_id"})

    require_columns(ROOT / "results/ranked/all_designs_scored.csv", set())
    require_columns(ROOT / "results/ranked/top_50.csv", set())
    require(ROOT / "results/wetlab_packet/final_report.md")
    require(ROOT / "results/wetlab_packet/pymol/view_all_top50.pml")
    require(ROOT / "logs/pipeline_progress_latest.log")

    print("smoke_stage_io_contracts passed")


if __name__ == "__main__":
    main()
