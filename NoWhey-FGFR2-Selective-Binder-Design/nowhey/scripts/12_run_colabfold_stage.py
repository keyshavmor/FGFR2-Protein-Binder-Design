#!/usr/bin/env python
"""Run ColabFold/AlphaFold-Multimer or write smoke prediction artifacts."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from pipeline_utils import ensure_dirs, executable_exists, parse_pdb_atoms, project_root, read_csv


def parse_fasta(path: Path) -> list[tuple[str, str]]:
    """Return FASTA records as ``(header, sequence)`` pairs."""

    records: list[tuple[str, str]] = []
    header = ""
    chunks: list[str] = []
    if not path.exists():
        return records
    with path.open() as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header:
                    records.append((header, "".join(chunks)))
                header = line[1:]
                chunks = []
            else:
                chunks.append(line)
    if header:
        records.append((header, "".join(chunks)))
    return records


def atom_line(serial: int, name: str, resn: str, chain: str, resi: int, x: float, y: float, z: float, b: float = 90.0) -> str:
    """Format one ATOM record with pLDDT-like values in the B-factor field."""

    return (
        f"ATOM  {serial:5d} {name:<4} {resn:>3} {chain}{resi:4d}    "
        f"{x:8.3f}{y:8.3f}{z:8.3f}  1.00{b:6.2f}           C"
    )


def write_mock_prediction(root: Path, outdir: Path, screen: str, design_id: str, sequence: str, index: int) -> None:
    """Write a tiny ColabFold-like JSON/PDB pair for smoke tests."""

    target_name = "fgfr2_1djs_receptor_chainA_clean.pdb" if screen == "fgfr2" else "fgfr1_1evt_receptor_clean.pdb"
    target_atoms = parse_pdb_atoms(root / "results/prepared" / target_name)
    lines = [atom.line for atom in target_atoms if atom.chain == "A"]
    serial = len(lines) + 1
    near = screen == "fgfr2"
    hotspot_atoms = [a for a in target_atoms if a.chain == "A" and a.resi in {166, 169, 284} and a.name == "CA"]
    if near and hotspot_atoms:
        base_x = sum(a.x for a in hotspot_atoms) / len(hotspot_atoms)
        base_y = sum(a.y for a in hotspot_atoms) / len(hotspot_atoms)
        base_z = sum(a.z for a in hotspot_atoms) / len(hotspot_atoms)
    else:
        base_x = base_y = base_z = 80.0
    for i, _aa in enumerate(sequence[:50]):
        lines.append(atom_line(serial, "CA", "ALA", "B", i + 1, base_x + (i % 6) * 0.9 - 2.0, base_y + 0.8 * ((i // 6) % 3) - 1.0, base_z + i * 0.2 - 3.0, 88.0 if near else 72.0))
        serial += 1
    pdb_path = outdir / f"{design_id}_{screen}_unrelaxed_rank_001.pdb"
    pdb_path.write_text("\n".join(lines) + "\nTER\nEND\n")
    metrics = {
        "iptm": round(0.90 - 0.015 * index, 4) if near else round(0.20 + 0.01 * index, 4),
        "ptm": round(0.66 - 0.01 * index, 4) if near else round(0.45, 4),
        "plddt_mean": 88.0 if near else 72.0,
        "interface_pae_median": round(4.0 + 0.5 * index, 3) if near else round(18.0, 3),
        "pdb_path": str(pdb_path.relative_to(root)),
    }
    (outdir / f"{design_id}_{screen}_scores_rank_001.json").write_text(json.dumps(metrics, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ColabFold/AF2-Multimer scoring when available.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--screen", choices=["fgfr2", "fgfr1"], default="fgfr2")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mock", action="store_true", help="Write synthetic ColabFold-like outputs for smoke tests.")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    fasta = root / ("results/prefilter/candidates_for_fgfr2_colabfold_paired.fasta" if args.screen == "fgfr2" else "results/colabfold_fgfr1/candidates_for_fgfr1_colabfold_paired.fasta")
    outdir = root / f"results/colabfold_{args.screen}"
    command = ["colabfold_batch", "--model-type", "alphafold2_multimer_v3", "--num-recycle", "3", "--num-models", "1", "--num-seeds", "1", str(fasta), str(outdir)]
    (outdir / f"run_colabfold_{args.screen}.sh").write_text("#!/usr/bin/env bash\nset -euo pipefail\ncd \"$(dirname \"$0\")/../..\"\n" + " ".join(command) + "\n")
    if args.mock:
        seq_rows = {r.get("design_id"): r.get("sequence", "") for r in read_csv(root / "results/prefilter/candidates_for_fgfr2_colabfold.csv")} if (root / "results/prefilter/candidates_for_fgfr2_colabfold.csv").exists() else {}
        for idx, (header, _paired) in enumerate(parse_fasta(fasta), start=1):
            design_id = header.replace("_fgfr2", "").replace("_fgfr1", "").split()[0]
            write_mock_prediction(root, outdir, args.screen, design_id, seq_rows.get(design_id, "A" * 34), idx)
        print(f"wrote mock ColabFold {args.screen} outputs")
        return
    if args.dry_run or not executable_exists("colabfold_batch") or not fasta.exists():
        (outdir / "COLABFOLD_NOT_RUN.md").write_text(
            f"# ColabFold {args.screen.upper()} Not Run\n\n"
            f"- dry_run: `{args.dry_run}`\n"
            f"- colabfold_batch in PATH: `{executable_exists('colabfold_batch')}`\n"
            f"- FASTA exists: `{fasta.exists()}`\n\n"
            "Install LocalColabFold or a working ColabFold UV environment, then re-run this stage.\n"
        )
        if not args.dry_run:
            raise SystemExit(f"ColabFold {args.screen} is required for non-dry-run execution; see {outdir / 'COLABFOLD_NOT_RUN.md'}")
        print(f"ColabFold {args.screen} not run; wrote report")
        return
    subprocess.run(command, cwd=root, check=True)


if __name__ == "__main__":
    main()
