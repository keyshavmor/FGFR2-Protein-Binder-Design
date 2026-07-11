#!/usr/bin/env python
"""Parse ColabFold/AlphaFold-Multimer result files into a stage contract CSV."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_utils import ensure_dirs, project_root, write_csv

PARSE_FIELDS = [
    "design_id", "screen", "json_path", "pdb_path", "iptm", "ptm",
    "plddt_mean", "interface_pae_median",
]


def find_matching_structure(outdir: Path, stem_prefix: str) -> Path | None:
    """Find the PDB/mmCIF structure that belongs to a ColabFold score JSON."""

    candidates = [
        *outdir.glob(f"{stem_prefix}*.pdb"),
        *outdir.glob(f"{stem_prefix}*.cif"),
    ]
    return sorted(candidates)[0] if candidates else None


def normalize_design_id(json_path: Path, screen: str) -> str:
    """Recover the design id from common ColabFold and smoke-test filenames."""

    name = json_path.name
    for token in (f"_{screen}_scores", f"_{screen}_", "_scores", "_rank"):
        if token in name:
            return name.split(token, 1)[0]
    return json_path.stem.replace(f"_{screen}", "")


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse ColabFold outputs into a compact CSV.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--screen", choices=["fgfr2", "fgfr1"], default="fgfr2")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    outdir = root / f"results/colabfold_{args.screen}"
    rows = []
    for json_path in sorted(set(outdir.glob("*rank*.json")) | set(outdir.glob("*scores*.json"))):
        try:
            data = json.loads(json_path.read_text())
        except json.JSONDecodeError:
            data = {}
        design_id = normalize_design_id(json_path, args.screen)
        structure = Path(data.get("pdb_path", "")) if data.get("pdb_path") else find_matching_structure(outdir, design_id)
        if structure and not structure.is_absolute():
            structure = root / structure
        rows.append({
            "design_id": design_id,
            "screen": args.screen,
            "json_path": str(json_path.relative_to(root)),
            "pdb_path": str(structure.relative_to(root)) if structure and structure.exists() else "",
            "iptm": data.get("iptm", ""),
            "ptm": data.get("ptm", ""),
            "plddt_mean": data.get("plddt_mean", data.get("mean_plddt", "")),
            "interface_pae_median": data.get("interface_pae_median", data.get("pae_median", "")),
        })
    write_csv(root / f"results/metrics/{args.screen}_colabfold_parse.csv", rows, fieldnames=PARSE_FIELDS)
    print(f"parsed {len(rows)} ColabFold {args.screen} records")


if __name__ == "__main__":
    main()
