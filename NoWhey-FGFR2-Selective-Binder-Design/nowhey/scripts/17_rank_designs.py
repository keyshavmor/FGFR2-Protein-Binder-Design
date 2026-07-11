#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_utils import append_jsonl, assess_peptide_sequence, clamp, ensure_dirs, project_root, read_csv, safe_design_id, write_csv, write_fasta


def num(row: dict, key: str, default: float = 0.0) -> float:
    try:
        value = row.get(key, "")
        return default if value == "" or value is None else float(value)
    except ValueError:
        return default


def truthy(row: dict, key: str) -> bool:
    return str(row.get(key, "")).lower() in {"true", "1", "yes"}


def score_row(row: dict) -> float:
    fgfr2_ipsae = num(row, "fgfr2_ipsae_official", num(row, "fgfr2_ipsae_fallback", 0.0))
    fgfr1_ipsae = num(row, "fgfr1_ipsae_official", num(row, "fgfr1_ipsae_fallback", 0.0))
    fgfr2_pae = num(row, "fgfr2_interface_pae_median", 99.0)
    fgfr1_pae = num(row, "fgfr1_interface_pae_median", 99.0)
    fgfr2_hot = num(row, "fgfr2_hotspot_total_heavy_atom_contacts", 0.0)
    fgfr2_contacts = num(row, "fgfr2_total_interface_heavy_atom_contacts", 0.0)
    fgfr1_contacts = num(row, "fgfr1_total_interface_heavy_atom_contacts", 0.0)
    binder_plddt = num(row, "fgfr2_binder_plddt_mean", 0.0)
    interface_plddt = num(row, "fgfr2_interface_plddt_mean", 0.0)
    footprint = num(row, "fgfr2_fgf_footprint_overlap_count", 0.0)
    score = 0.0
    score += 45.0 * fgfr2_ipsae
    score += 20.0 * clamp((10.0 - fgfr2_pae) / 10.0)
    score += 10.0 * clamp((5.0 - fgfr2_pae) / 5.0)
    score += 20.0 * clamp(fgfr2_hot / 20.0)
    score += 10.0 * int(truthy(row, "fgfr2_all_3_hotspots_contacted"))
    score += 5.0 * clamp((fgfr2_contacts - 20.0) / 60.0)
    score += 5.0 * clamp((binder_plddt - 70.0) / 25.0)
    score += 5.0 * clamp((interface_plddt - 70.0) / 25.0)
    score += 5.0 * clamp(footprint / 10.0)
    score -= 55.0 * fgfr1_ipsae
    score -= 25.0 * clamp(fgfr1_contacts / 20.0)
    score += 10.0 * clamp((fgfr1_pae - 10.0) / 5.0)
    if fgfr1_contacts >= 8 and fgfr1_pae <= 10.0:
        score -= 75.0
    if fgfr1_contacts >= 20:
        score -= 100.0
    if fgfr1_ipsae >= 0.25:
        score -= 100.0
    if fgfr2_pae > 10.0:
        score -= 100.0
    if not truthy(row, "fgfr2_at_least_2_hotspots_contacted"):
        score -= 100.0
    return score


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank FGFR2 binders with FGFR1 specificity penalties.")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    fgfr2 = read_csv(root / "results/metrics/fgfr2_interface_metrics_with_ipsae.csv") if (root / "results/metrics/fgfr2_interface_metrics_with_ipsae.csv").exists() else []
    fgfr1 = read_csv(root / "results/metrics/fgfr1_interface_metrics_with_ipsae.csv") if (root / "results/metrics/fgfr1_interface_metrics_with_ipsae.csv").exists() else []
    fgfr1_by_id = {r.get("design_id"): r for r in fgfr1}
    seqs = read_csv(root / "results/prefilter/candidates_for_fgfr2_colabfold.csv") if (root / "results/prefilter/candidates_for_fgfr2_colabfold.csv").exists() else []
    seq_by_id = {r.get("design_id"): r for r in seqs}
    merged = []
    for row in fgfr2:
        did = row.get("design_id", "")
        combo = {**seq_by_id.get(did, {}), **row, **fgfr1_by_id.get(did, {})}
        if combo.get("sequence"):
            qc = assess_peptide_sequence(combo["sequence"])
            combo.update({k: v for k, v in qc.items() if k != "sequence"})
            combo["sequence"] = qc["sequence"]
        combo["final_selectivity_score"] = round(score_row(combo), 4)
        peptide_ok = combo.get("peptide_filter_pass", "true") == "true"
        fgfr2_support = truthy(combo, "fgfr2_at_least_2_hotspots_contacted") or num(combo, "fgfr2_total_interface_heavy_atom_contacts", 0.0) >= 10
        fgfr2_pae_ok = num(combo, "fgfr2_interface_pae_median", 99.0) <= 10.0
        fgfr1_offtarget = truthy(combo, "fgfr1_confident_offtarget_flag")
        combo["decision"] = "ranked" if combo["final_selectivity_score"] > -100 and peptide_ok and fgfr2_support and fgfr2_pae_ok and not fgfr1_offtarget else "reject"
        merged.append(combo)
    merged.sort(key=lambda r: float(r["final_selectivity_score"]), reverse=True)
    for idx, row in enumerate(merged, start=1):
        row["rank"] = idx
        did = safe_design_id(row.get("design_id", f"rank_{idx:03d}"))
        append_jsonl(root / "logs/designs" / f"{did}.jsonl", {
            "stage": "ranking",
            "status": row["decision"],
            "rank": idx,
            "final_selectivity_score": row.get("final_selectivity_score"),
            "fgfr2_ipsae": row.get("fgfr2_ipsae_official") or row.get("fgfr2_ipsae_fallback", ""),
            "fgfr2_interface_pae_median": row.get("fgfr2_interface_pae_median", ""),
            "fgfr2_hotspot_total_heavy_atom_contacts": row.get("fgfr2_hotspot_total_heavy_atom_contacts", ""),
            "fgfr1_ipsae": row.get("fgfr1_ipsae_official") or row.get("fgfr1_ipsae_fallback", ""),
            "fgfr1_total_interface_heavy_atom_contacts": row.get("fgfr1_total_interface_heavy_atom_contacts", ""),
            "peptide_filter_pass": row.get("peptide_filter_pass", ""),
            "peptide_filter_reasons": row.get("peptide_filter_reasons", ""),
        })
        append_jsonl(root / "logs/design_results.jsonl", {
            "stage": "ranking",
            "design_id": row.get("design_id", ""),
            "rank": idx,
            "decision": row["decision"],
            "final_selectivity_score": row.get("final_selectivity_score"),
        })
    outdir = root / "results/ranked"
    write_csv(outdir / "all_designs_scored.csv", merged)
    with (outdir / "all_designs_scored.jsonl").open("w") as handle:
        for row in merged:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    top50 = merged[:50]
    write_csv(outdir / "top_50.csv", top50)
    write_fasta(outdir / "top_50_for_submission.fasta", [(f"rank{int(r['rank']):03d}|design_id={r.get('design_id','')}|fgfr2_ipsae={r.get('fgfr2_ipsae_official') or r.get('fgfr2_ipsae_fallback','')}|fgfr2_pae={r.get('fgfr2_interface_pae_median','')}|fgfr1_ipsae={r.get('fgfr1_ipsae_official') or r.get('fgfr1_ipsae_fallback','')}|fgfr1_contacts={r.get('fgfr1_total_interface_heavy_atom_contacts','')}", r.get("sequence", "")) for r in top50 if r.get("sequence")])
    for filename, rows, title in [("top_50.md", top50, "Top 50"), ("top_10_for_manual_review.md", top50[:10], "Top 10 Manual Review")]:
        with (outdir / filename).open("w") as handle:
            handle.write(f"# {title} Computational Candidates\n\n")
            handle.write("These are computational candidates. Wet-lab validation against FGFR2 and FGFR1 is mandatory.\n\n")
            for row in rows:
                handle.write(f"- rank {row['rank']}: `{row.get('design_id','')}`, score {row['final_selectivity_score']}\n")
    print(f"ranked {len(merged)} designs")


if __name__ == "__main__":
    main()
