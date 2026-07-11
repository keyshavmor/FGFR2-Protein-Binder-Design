#!/usr/bin/env python
"""Run RFdiffusion or create deterministic smoke backbones.

RFdiffusion is the backbone-generation block.  A real run requires the upstream
RFdiffusion checkout and an official complex checkpoint.  Smoke mode writes a
small synthetic target+binder PDB so the rest of the pipeline can be tested
without downloading model weights.
"""
from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from pipeline_utils import ensure_dirs, parse_pdb_atoms, project_root, write_csv

BACKBONE_FIELDS = [
    "backbone_id",
    "pdb_path",
    "manual_hotspots_within_6A",
    "contacts_all_3_manual_hotspots",
    "geometry_prefilter_pass",
]


def preferred_rfdiffusion_python(root: Path) -> Path | None:
    env_value = os.environ.get("RFDIFFUSION_PYTHON")
    if env_value:
        return Path(env_value)
    for candidate in [
        root / "envs/rfdiffusion/.venv/bin/python",
        root / "../.venv/bin/python",
    ]:
        if candidate.exists():
            return candidate
    return None


def rfdiffusion_env(root: Path) -> dict[str, str]:
    env = os.environ.copy()
    python_bin = preferred_rfdiffusion_python(root)
    if python_bin:
        env["RFDIFFUSION_PYTHON"] = str(python_bin)
    pythonpath = [
        str(root / "external/RFdiffusion"),
        str(root / "external/RFdiffusion/env/SE3Transformer"),
    ]
    if env.get("PYTHONPATH"):
        pythonpath.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(pythonpath)
    env["DGLBACKEND"] = "pytorch"
    return env


def _atom_line(serial: int, name: str, resn: str, chain: str, resi: int, x: float, y: float, z: float) -> str:
    """Format one simple ATOM record for smoke-test PDB output."""

    return (
        f"ATOM  {serial:5d} {name:<4} {resn:>3} {chain}{resi:4d}    "
        f"{x:8.3f}{y:8.3f}{z:8.3f}  1.00 80.00           C"
    )


def write_mock_backbone(root: Path) -> Path:
    """Write a tiny pseudo-complex shaped like an RFdiffusion output.

    The target chain is copied from the prepared FGFR2 receptor to preserve real
    residue numbering.  The binder chain is a short pseudo-helix placeholder.
    It is only used for smoke testing plumbing and must not be interpreted as a
    real design.
    """

    prepared = root / "results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb"
    atoms = parse_pdb_atoms(prepared)
    out = root / "results/rfdiffusion_backbones/fgfr2_hotspot_mock_000.pdb"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [atom.line for atom in atoms if atom.chain == "A"]
    serial = len(lines) + 1
    for i in range(34):
        lines.append(_atom_line(serial, "CA", "ALA", "B", i + 1, 8.0 + (i % 6) * 1.4, 1.5 * ((i // 6) % 3), 10.0 + i * 0.35))
        serial += 1
    out.write_text("\n".join(lines) + "\nTER\nEND\n")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RFdiffusion if available, then summarize backbone geometry.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mock", action="store_true", help="Create one synthetic backbone for smoke tests.")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    cmd = root / "results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh"
    missing = []
    if not (root / "external/RFdiffusion/scripts/run_inference.py").exists():
        missing.append("external/RFdiffusion/scripts/run_inference.py")
    ckpt_dirs = [root / "model_store/rfdiffusion", root / "external/RFdiffusion/models"]
    if not any((ckpt_dir / name).exists() for ckpt_dir in ckpt_dirs for name in ["Complex_base_ckpt.pt", "Complex_Fold_base_ckpt.pt", "Base_ckpt.pt"]):
        missing.append("model_store/rfdiffusion or external/RFdiffusion/models {Complex_base_ckpt.pt|Complex_Fold_base_ckpt.pt|Base_ckpt.pt}")
    if args.mock:
        mock_path = write_mock_backbone(root)
        print(f"wrote mock RFdiffusion backbone: {mock_path.relative_to(root)}")
    elif missing or args.dry_run:
        (root / "results/rfdiffusion_backbones/RFDIFFUSION_NOT_RUN.md").write_text(
            "# RFdiffusion Not Run\n\n"
            + ("Dry-run mode was requested.\n\n" if args.dry_run else "")
            + "Missing required files:\n\n"
            + "".join(f"- `{item}`\n" for item in missing)
            + "\nAfter installing RFdiffusion and official checkpoints, run `bash results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh` or re-run the top pipeline without `--dry-run`.\n"
        )
        if missing and not args.dry_run:
            raise SystemExit("RFdiffusion is required for non-dry-run execution; see results/rfdiffusion_backbones/RFDIFFUSION_NOT_RUN.md")
    else:
        env = rfdiffusion_env(root)
        subprocess.run(["bash", str(cmd)], cwd=root, check=True, env=env)
    rows = []
    for pdb in sorted((root / "results/rfdiffusion_backbones").glob("*.pdb")):
        rows.append({
            "backbone_id": pdb.stem,
            "pdb_path": str(pdb.relative_to(root)),
            "manual_hotspots_within_6A": "",
            "contacts_all_3_manual_hotspots": "",
            "geometry_prefilter_pass": "",
        })
    write_csv(root / "results/prefilter/backbone_geometry_scores.csv", rows, fieldnames=BACKBONE_FIELDS)
    print("wrote results/prefilter/backbone_geometry_scores.csv")


if __name__ == "__main__":
    main()
