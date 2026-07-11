#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(cmd: list[str], tmp_root: Path) -> None:
    result = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout)
    if result.returncode != 0:
        raise SystemExit(f"Command failed in {tmp_root}: {' '.join(cmd)}")


def assert_exists(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"Expected file missing: {path}")


def main() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    from pipeline_utils import assess_peptide_sequence

    good_seq = "AEKQSTNRYDGPAEKQSTNRYDGPAEKQSTNRYDGPAEKQSTNRYDGP"
    bad_seq = "CCCCCCVVVVVVVVVVVVVVVVVVVV"
    too_short_seq = "AEKQSTNR"
    too_long_seq = "AEKQSTNRYDGP" * 5
    good_qc = assess_peptide_sequence(good_seq)
    bad_qc = assess_peptide_sequence(bad_seq)
    too_short_qc = assess_peptide_sequence(too_short_seq)
    too_long_qc = assess_peptide_sequence(too_long_seq)
    assert good_qc["peptide_filter_pass"] == "true", good_qc
    assert bad_qc["peptide_filter_pass"] == "false", bad_qc
    assert too_short_qc["peptide_filter_pass"] == "false", too_short_qc
    assert "length_outside_10_50" in too_short_qc["peptide_filter_reasons"], too_short_qc
    assert too_long_qc["peptide_filter_pass"] == "false", too_long_qc
    assert "length_outside_10_50" in too_long_qc["peptide_filter_reasons"], too_long_qc

    with tempfile.TemporaryDirectory(prefix="nowhey_smoke_") as tmp:
        tmp_root = Path(tmp)
        for rel in [
            "results/prefilter",
            "results/metrics",
            "results/ranked",
            "results/wetlab_packet",
            "logs/designs",
        ]:
            (tmp_root / rel).mkdir(parents=True, exist_ok=True)

        write_csv(tmp_root / "results/prefilter/candidates_for_fgfr2_colabfold.csv", [{
            "design_id": "design_pass",
            "sequence": good_seq,
            "backbone_id": "mock_backbone",
        }])
        write_csv(tmp_root / "results/metrics/fgfr2_interface_metrics_with_ipsae.csv", [{
            "design_id": "design_pass",
            "fgfr2_ipsae_official": "0.92",
            "fgfr2_interface_pae_median": "2.4",
            "fgfr2_interface_pae_p90": "4.0",
            "fgfr2_hotspot_total_heavy_atom_contacts": "18",
            "fgfr2_hotspot_166_contacts": "6",
            "fgfr2_hotspot_169_contacts": "7",
            "fgfr2_hotspot_284_contacts": "5",
            "fgfr2_all_3_hotspots_contacted": "true",
            "fgfr2_at_least_2_hotspots_contacted": "true",
            "fgfr2_total_interface_heavy_atom_contacts": "46",
            "fgfr2_binder_plddt_mean": "88",
            "fgfr2_interface_plddt_mean": "84",
            "fgfr2_fgf_footprint_overlap_count": "7",
            "fgfr2_pdb_path": "results/colabfold_fgfr2/design_pass.pdb",
        }])
        write_csv(tmp_root / "results/metrics/fgfr1_interface_metrics_with_ipsae.csv", [{
            "design_id": "design_pass",
            "fgfr1_ipsae_official": "0.08",
            "fgfr1_interface_pae_median": "16.2",
            "fgfr1_interface_pae_p90": "18.0",
            "fgfr1_total_interface_heavy_atom_contacts": "2",
            "fgfr1_confident_offtarget_flag": "false",
        }])

        run([sys.executable, str(ROOT / "scripts/17_rank_designs.py"), "--root", str(tmp_root)], tmp_root)
        run([sys.executable, str(ROOT / "scripts/19_make_top50_packet.py"), "--root", str(tmp_root), "--top-n", "1"], tmp_root)

        assert_exists(tmp_root / "results/ranked/top_50.csv")
        assert_exists(tmp_root / "results/wetlab_packet/top_50_summary.csv")
        assert_exists(tmp_root / "results/wetlab_packet/top_50_for_submission.fasta")
        assert_exists(tmp_root / "results/wetlab_packet/fastas/rank_001_design_pass.fasta")
        assert_exists(tmp_root / "results/wetlab_packet/pymol/top_001_design_pass.pml")
        assert_exists(tmp_root / "logs/designs/design_pass.jsonl")
        assert_exists(tmp_root / "logs/design_results.jsonl")

        log_lines = (tmp_root / "logs/designs/design_pass.jsonl").read_text().strip().splitlines()
        if len(log_lines) < 2:
            raise SystemExit("Expected ranking and top50_packet entries in design log")
        exported = json.loads(log_lines[-1])
        for key in ["fgfr2_ipsae", "fgfr2_interface_pae_median", "fgfr1_ipsae", "fasta_path", "pymol_script_path"]:
            if key not in exported:
                raise SystemExit(f"Missing key in finished-design log: {key}")

    print("smoke_mock_finished_design passed")


if __name__ == "__main__":
    main()
