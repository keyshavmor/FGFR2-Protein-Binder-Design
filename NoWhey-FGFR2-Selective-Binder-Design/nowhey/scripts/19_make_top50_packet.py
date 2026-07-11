#!/usr/bin/env python
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_utils import append_jsonl, ensure_dirs, project_root, read_csv, safe_design_id, write_csv, write_fasta, write_json


def metric(row: dict, key: str, fallback: str = "") -> str:
    return row.get(key) or fallback


def fasta_header(row: dict, rank: int) -> str:
    return (
        f"rank{rank:03d}|design_id={row.get('design_id','')}"
        f"|fgfr2_ipsae={metric(row, 'fgfr2_ipsae_official', row.get('fgfr2_ipsae_fallback',''))}"
        f"|fgfr2_pae={row.get('fgfr2_interface_pae_median','')}"
        f"|fgfr1_ipsae={metric(row, 'fgfr1_ipsae_official', row.get('fgfr1_ipsae_fallback',''))}"
        f"|fgfr1_contacts={row.get('fgfr1_total_interface_heavy_atom_contacts','')}"
    )


def write_design_pymol(path: Path, row: dict) -> None:
    fgfr2_pdb = row.get("fgfr2_pdb_path") or row.get("pdb_path") or ""
    fgfr1_pdb = row.get("fgfr1_pdb_path") or ""
    lines = [
        "load results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb, FGFR2",
        "hide everything",
        "show cartoon, FGFR2",
        "color slate, FGFR2",
        "select manual_hotspots, chain A and resi 166+169+284",
        "show sticks, manual_hotspots",
        "color magenta, manual_hotspots",
        'label manual_hotspots and name CA, "%s%s" % (resn,resi)',
    ]
    if fgfr2_pdb:
        lines.extend([
            f"load {fgfr2_pdb}, FGFR2_complex",
            "show cartoon, FGFR2_complex",
            "select binder, FGFR2_complex and chain B",
            "show cartoon, binder",
            "color orange, binder",
        ])
    if fgfr1_pdb:
        lines.extend([
            f"load {fgfr1_pdb}, FGFR1_counter",
            "show cartoon, FGFR1_counter",
            "color gray70, FGFR1_counter",
        ])
    lines.extend(["zoom manual_hotspots, 15", ""])
    path.write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description="Create top-50 wet-lab/submission packet.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--top-n", type=int, default=50)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    packet = root / "results/wetlab_packet"
    pymol = packet / "pymol"
    fastas = packet / "fastas"
    design_logs = packet / "design_logs"
    pymol.mkdir(parents=True, exist_ok=True)
    fastas.mkdir(parents=True, exist_ok=True)
    design_logs.mkdir(parents=True, exist_ok=True)
    rows = read_csv(root / "results/ranked/top_50.csv") if (root / "results/ranked/top_50.csv").exists() else []
    rows = rows[: args.top_n]
    fasta_records = []
    for i, row in enumerate(rows, start=1):
        rank = int(row.get("rank") or i)
        did = safe_design_id(row.get("design_id") or f"rank_{rank:03d}")
        row["rank"] = rank
        row["individual_fasta_path"] = f"results/wetlab_packet/fastas/rank_{rank:03d}_{did}.fasta"
        row["pymol_script_path"] = f"results/wetlab_packet/pymol/top_{rank:03d}_{did}.pml"
        row["design_log_path"] = f"logs/designs/{did}.jsonl"
        if row.get("sequence"):
            header = fasta_header(row, rank)
            fasta_records.append((header, row["sequence"]))
            write_fasta(root / row["individual_fasta_path"], [(header, row["sequence"])])
        write_design_pymol(root / row["pymol_script_path"], row)
        summary = {
            "stage": "top50_packet",
            "status": "exported_finished_design",
            "rank": rank,
            "design_id": row.get("design_id", ""),
            "final_selectivity_score": row.get("final_selectivity_score", ""),
            "fgfr2_ipsae": metric(row, "fgfr2_ipsae_official", row.get("fgfr2_ipsae_fallback", "")),
            "fgfr2_interface_pae_median": row.get("fgfr2_interface_pae_median", ""),
            "fgfr2_hotspot_total_heavy_atom_contacts": row.get("fgfr2_hotspot_total_heavy_atom_contacts", ""),
            "fgfr2_hotspot_166_contacts": row.get("fgfr2_hotspot_166_contacts", ""),
            "fgfr2_hotspot_169_contacts": row.get("fgfr2_hotspot_169_contacts", ""),
            "fgfr2_hotspot_284_contacts": row.get("fgfr2_hotspot_284_contacts", ""),
            "fgfr1_ipsae": metric(row, "fgfr1_ipsae_official", row.get("fgfr1_ipsae_fallback", "")),
            "fgfr1_total_interface_heavy_atom_contacts": row.get("fgfr1_total_interface_heavy_atom_contacts", ""),
            "peptide_filter_pass": row.get("peptide_filter_pass", ""),
            "peptide_filter_reasons": row.get("peptide_filter_reasons", ""),
            "fasta_path": row["individual_fasta_path"],
            "pymol_script_path": row["pymol_script_path"],
        }
        append_jsonl(root / "logs/designs" / f"{did}.jsonl", summary)
        append_jsonl(root / "logs/design_results.jsonl", summary)
        write_json(design_logs / f"{did}.json", summary)

    write_csv(packet / "top_50_summary.csv", rows)
    write_fasta(packet / "top_50_for_submission.fasta", fasta_records)
    with (packet / "top_50_human_readable.md").open("w") as handle:
        handle.write("# Top-50 FGFR2/FGFR1 Selective Binder Packet\n\n")
        handle.write("These are computational candidates. No computational score guarantees binding or selectivity. Wet-lab validation against FGFR2 and FGFR1 is mandatory.\n\n")
        for row in rows:
            handle.write(f"## Rank {row.get('rank')}: {row.get('design_id','')}\n\n")
            handle.write(f"- final selectivity score: {row.get('final_selectivity_score','')}\n")
            handle.write(f"- FGFR2 ipSAE: {row.get('fgfr2_ipsae_official') or row.get('fgfr2_ipsae_fallback','')}\n")
            handle.write(f"- FGFR2 hotspot contacts: {row.get('fgfr2_hotspot_total_heavy_atom_contacts','')}\n")
            handle.write(f"- FGFR1 ipSAE: {row.get('fgfr1_ipsae_official') or row.get('fgfr1_ipsae_fallback','')}\n")
            handle.write(f"- FGFR1 contacts: {row.get('fgfr1_total_interface_heavy_atom_contacts','')}\n")
            handle.write(f"- peptide filter: {row.get('peptide_filter_pass','')} {row.get('peptide_filter_reasons','')}\n")
            handle.write(f"- FASTA: `{row.get('individual_fasta_path','')}`\n")
            handle.write(f"- PyMOL: `{row.get('pymol_script_path','')}`\n\n")
    combined = pymol / "view_all_top50.pml"
    with combined.open("w") as handle:
        handle.write("hide everything\n")
        for i, row in enumerate(rows, start=1):
            handle.write(f"run {row.get('pymol_script_path')}\n")
    (packet / "top_50_summary.xlsx").write_text("Open results/wetlab_packet/top_50_summary.csv if Excel export dependencies are unavailable.\n")
    for subdir in ("top_complexes_fgfr2", "top_complexes_fgfr1", "design_logs", "fastas"):
        (packet / subdir).mkdir(exist_ok=True)
    print("wrote top-50 packet")


if __name__ == "__main__":
    main()
