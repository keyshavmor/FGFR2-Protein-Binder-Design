#!/usr/bin/env python
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Preflight a stage Python environment.")
    parser.add_argument("--stage", required=True)
    parser.add_argument("--packages", default="")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path.cwd()
    packages = [item.strip() for item in args.packages.split(",") if item.strip()]
    missing = [pkg for pkg in packages if importlib.util.find_spec(pkg) is None]
    extra_checks: dict[str, object] = {}
    extra_errors: list[str] = []

    if args.stage == "02_rfdiffusion" and not missing:
        try:
            import torch
            import dgl

            cuda_available = torch.cuda.is_available()
            extra_checks["torch_version"] = getattr(torch, "__version__", "")
            extra_checks["torch_cuda"] = getattr(torch.version, "cuda", None)
            extra_checks["torch_cuda_available"] = cuda_available
            extra_checks["dgl_version"] = getattr(dgl, "__version__", "")
            if cuda_available:
                try:
                    graph = dgl.graph(([0], [1]), device="cuda:0")
                    graph.edges()
                    extra_checks["dgl_cuda_graph"] = "ok"
                except Exception as exc:  # noqa: BLE001 - preflight should report exact library failure.
                    extra_checks["dgl_cuda_graph"] = "failed"
                    extra_checks["dgl_cuda_error"] = f"{type(exc).__name__}: {exc}"
                    extra_errors.append(
                        "DGL is installed, but this build does not support CUDA. "
                        "Install a CUDA-enabled DGL build for the RFdiffusion environment."
                    )
            else:
                extra_checks["dgl_cuda_graph"] = "skipped_no_cuda"
        except Exception as exc:  # noqa: BLE001 - keep preflight diagnostic broad.
            extra_checks["rfdiffusion_cuda_preflight_error"] = f"{type(exc).__name__}: {exc}"
            extra_errors.append("RFdiffusion CUDA/DGL preflight failed.")

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stage": args.stage,
        "python": sys.executable,
        "python_version": sys.version,
        "packages_checked": packages,
        "missing_packages": missing,
        "extra_checks": extra_checks,
        "extra_errors": extra_errors,
        "pythonpath": os.environ.get("PYTHONPATH", ""),
        "status": "failed" if missing or extra_errors else "ok",
    }
    out = root / "results/status" / f"{args.stage}_preflight.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n")
    if missing:
        print(f"ERROR: stage {args.stage} missing packages: {', '.join(missing)}", file=sys.stderr)
        print(f"Wrote {out}", file=sys.stderr)
        raise SystemExit(86)
    if extra_errors:
        for error in extra_errors:
            print(f"ERROR: {error}", file=sys.stderr)
        if extra_checks.get("dgl_cuda_error"):
            print(f"DGL CUDA error: {extra_checks['dgl_cuda_error']}", file=sys.stderr)
        print(f"Wrote {out}", file=sys.stderr)
        raise SystemExit(87)
    print(f"preflight ok: {args.stage} ({sys.executable})")


if __name__ == "__main__":
    main()
