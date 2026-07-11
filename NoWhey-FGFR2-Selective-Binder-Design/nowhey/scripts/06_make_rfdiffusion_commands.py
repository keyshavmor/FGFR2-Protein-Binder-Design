#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_utils import ensure_dirs, parse_pdb_atoms, protein_atoms, project_root, residues, write_json


def crop_segments(path: Path) -> list[tuple[int, int]]:
    keys = [key for key in residues(protein_atoms(parse_pdb_atoms(path))).keys() if key[0] == "A"]
    if not keys:
        raise SystemExit(f"No chain A protein residues found in {path}")
    nums = sorted({key[1] for key in keys})
    segments: list[tuple[int, int]] = []
    start = prev = nums[0]
    for num in nums[1:]:
        if num == prev + 1:
            prev = num
        else:
            segments.append((start, prev))
            start = prev = num
    segments.append((start, prev))
    return segments


def segment_text(segments: list[tuple[int, int]], chain: str = "A") -> str:
    return "/".join(f"{chain}{start}-{end}" if start != end else f"{chain}{start}" for start, end in segments)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate RFdiffusion commands for FGFR2 hotspots.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--mode", default="sprint", choices=["sprint", "standard", "production", "strict50"])
    parser.add_argument("--num-backbones", type=int, default=200)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    rec_path = root / "results/hotspot_discovery/recommended_hotspots.json"
    rec = json.loads(rec_path.read_text()) if rec_path.exists() else {"expanded_hotspots": ["A166", "A169", "A284"]}
    hotspots = rec.get("expanded_hotspots", ["A166", "A169", "A284"])[:6]
    length = {"sprint": (10, 50), "standard": (10, 50), "production": (10, 50), "strict50": (10, 50)}[args.mode]
    crop = root / "results/prepared/fgfr2_1djs_hotspot_crop_24A.pdb"
    segments = crop_segments(crop)
    receptor_contig = segment_text(segments)
    hot_arg = ",".join(hotspots)
    ckpt_dirs = [root / "model_store/rfdiffusion", root / "external/RFdiffusion/models"]
    found_ckpt = next(
        (
            ckpt_dir / name
            for ckpt_dir in ckpt_dirs
            for name in ["Complex_base_ckpt.pt", "Complex_Fold_base_ckpt.pt", "Base_ckpt.pt"]
            if (ckpt_dir / name).exists()
        ),
        None,
    )
    ckpt_arg = f" inference.ckpt_override_path={found_ckpt.relative_to(root)}" if found_ckpt else ""
    command = (
        "\"${PYTHON_BIN}\" external/RFdiffusion/scripts/run_inference.py "
        f"inference.input_pdb={crop.relative_to(root)} "
        "inference.output_prefix=results/rfdiffusion_backbones/fgfr2_hotspot "
        f"inference.num_designs={args.num_backbones} "
        f"'contigmap.contigs=[{receptor_contig}/0 {length[0]}-{length[1]}]' "
        f"'ppi.hotspot_res=[{hot_arg}]' "
        "denoiser.noise_scale_ca=0.5 denoiser.noise_scale_frame=0.5"
        f"{ckpt_arg}"
    )
    out = root / "results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh"
    out.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "cd \"$(dirname \"$0\")/../..\"\n"
        "PYTHON_BIN=\"${RFDIFFUSION_PYTHON:-${PYTHON_BIN:-}}\"\n"
        "if [[ -z \"${PYTHON_BIN}\" ]]; then\n"
        "  if [[ -x \"envs/rfdiffusion/.venv/bin/python\" ]]; then\n"
        "    PYTHON_BIN=\"envs/rfdiffusion/.venv/bin/python\"\n"
        "  elif [[ -x \"../.venv/bin/python\" ]]; then\n"
        "    PYTHON_BIN=\"../.venv/bin/python\"\n"
        "  elif command -v python >/dev/null 2>&1; then\n"
        "    PYTHON_BIN=\"$(command -v python)\"\n"
        "  elif command -v python3 >/dev/null 2>&1; then\n"
        "    PYTHON_BIN=\"$(command -v python3)\"\n"
        "  else\n"
        "    echo \"ERROR: neither python nor python3 is available for RFdiffusion\" >&2\n"
        "    exit 127\n"
        "  fi\n"
        "fi\n"
        "echo \"[RFDIFFUSION] using Python: ${PYTHON_BIN}\"\n"
        "export PYTHONPATH=\"${PWD}/external/RFdiffusion:${PWD}/external/RFdiffusion/env/SE3Transformer:${PYTHONPATH:-}\"\n"
        "export DGLBACKEND=\"pytorch\"\n"
        "\"${PYTHON_BIN}\" - <<'PY'\n"
        "import importlib.util\n"
        "import sys\n"
        "required = ['torch', 'hydra', 'omegaconf', 'dgl', 'e3nn', 'pyrsistent', 'rfdiffusion', 'se3_transformer']\n"
        "missing = [name for name in required if importlib.util.find_spec(name) is None]\n"
        "if missing:\n"
        "    print('ERROR: RFdiffusion Python is missing required packages: ' + ', '.join(missing), file=sys.stderr)\n"
        "    print('Install the RFdiffusion environment or set RFDIFFUSION_PYTHON=/path/to/env/bin/python.', file=sys.stderr)\n"
        "    sys.exit(86)\n"
        "import torch, dgl\n"
        "if torch.cuda.is_available():\n"
        "    try:\n"
        "        graph = dgl.graph(([0], [1]), device='cuda:0')\n"
        "        graph.edges()\n"
        "    except Exception as exc:\n"
        "        print('ERROR: DGL is installed but this build does not support CUDA.', file=sys.stderr)\n"
        "        print('Install a CUDA-enabled DGL build in envs/rfdiffusion, or RFdiffusion will fail on GPU graphs.', file=sys.stderr)\n"
        "        print(f'DGL CUDA error: {type(exc).__name__}: {exc}', file=sys.stderr)\n"
        "        sys.exit(87)\n"
        "PY\n"
        + command
        + "\n"
    )
    manifest = {
        "mode": args.mode,
        "num_backbones": args.num_backbones,
        "hotspots": hotspots,
        "crop": str(crop.relative_to(root)),
        "target_residue_range": [segments[0][0], segments[-1][1]],
        "target_residue_segments": [list(segment) for segment in segments],
        "binder_length_range": list(length),
        "checkpoint_found": str(found_ckpt.relative_to(root)) if found_ckpt else None,
        "command": command,
        "dry_run": args.dry_run,
    }
    write_json(root / "results/rfdiffusion_backbones/rfdiffusion_command_manifest.json", manifest)
    print(f"wrote {out.relative_to(root)}")


if __name__ == "__main__":
    main()
