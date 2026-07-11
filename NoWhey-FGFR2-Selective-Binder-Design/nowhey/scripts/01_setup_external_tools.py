#!/usr/bin/env python
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from pipeline_utils import ensure_dirs, executable_exists, project_root, write_json

REPOS = {
    "RFdiffusion": "https://github.com/RosettaCommons/RFdiffusion",
    "ProteinMPNN": "https://github.com/dauparas/ProteinMPNN",
    "PeSTo": "https://github.com/LBM-EPFL/PeSTo",
    "PeSTo_Inference": "https://github.com/LBM-EPFL/PeSTo_Inference",
    "CARBonAra": "https://github.com/LBM-EPFL/CARBonAra",
    "IPSAE": "https://github.com/DunbrackLab/IPSAE",
}

CHECKPOINT_PRIORITY = ["Complex_base_ckpt.pt", "Complex_Fold_base_ckpt.pt", "Base_ckpt.pt"]


def run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    result = subprocess.run(cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.returncode, result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description="Clone/update external tools and report missing checkpoints.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--clone", action="store_true", help="Actually clone/update repositories. Default only audits.")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    external = root / "external"
    external.mkdir(exist_ok=True)
    status: list[dict] = []

    for name, url in REPOS.items():
        dest = external / name
        item = {"tool": name, "url": url, "path": str(dest.relative_to(root)), "status": "missing"}
        if dest.exists():
            item["status"] = "present"
            if args.clone and (dest / ".git").exists():
                code, output = run(["git", "pull", "--ff-only"], dest)
                item["update_returncode"] = code
                item["update_output_tail"] = output[-1200:]
        elif args.clone:
            if not executable_exists("git"):
                item["status"] = "missing_git"
            else:
                code, output = run(["git", "clone", url, str(dest)], root)
                item["status"] = "cloned" if code == 0 else "clone_failed"
                item["clone_returncode"] = code
                item["clone_output_tail"] = output[-1200:]
        status.append(item)

    rf_models = external / "RFdiffusion" / "models"
    checkpoints = [name for name in CHECKPOINT_PRIORITY if (rf_models / name).exists()]
    if not checkpoints:
        missing = root / "results/setup/MISSING_CHECKPOINTS.md"
        missing.write_text(
            "# Missing RFdiffusion Checkpoints\n\n"
            "No official RFdiffusion complex/binder checkpoint was found under "
            "`external/RFdiffusion/models/`.\n\n"
            "Place the first available official checkpoint from the upstream RFdiffusion "
            "documentation here, in this priority order:\n\n"
            "1. `Complex_base_ckpt.pt`\n"
            "2. `Complex_Fold_base_ckpt.pt`\n"
            "3. `Base_ckpt.pt` as a fallback only\n\n"
            "Do not use invented or unofficial checkpoint URLs.\n"
        )

    if not (external / "PeSTo_Inference").exists():
        (root / "results/setup/PESTO_NOT_AVAILABLE.md").write_text(
            "# PeSTo Inference Not Available\n\n"
            "`external/PeSTo_Inference` is not present. Selective hotspot discovery will "
            "continue with geometric exposure, FGF-footprint, and FGFR1 similarity terms; "
            "PeSTo probabilities will be recorded as unavailable.\n"
        )

    write_json(root / "results/setup/external_tools_status.json", {
        "clone_requested": args.clone,
        "tools": status,
        "rfdiffusion_checkpoints_found": checkpoints,
    })
    print("wrote results/setup/external_tools_status.json")


if __name__ == "__main__":
    main()

