#!/usr/bin/env python
from __future__ import annotations

import ast
import argparse
import sys
from pathlib import Path

from pipeline_utils import ensure_dirs, project_root, write_csv, write_json


STAGE_HINTS = {
    "pesto": {"torch", "scipy", "numpy"},
    "rfdiffusion": {"dgl", "hydra", "omegaconf", "e3nn", "torch"},
    "proteinmpnn": {"torch", "tqdm", "numpy"},
    "colabfold": {"jax", "openmm", "colabfold"},
    "ipsae": {"numpy", "pandas", "Bio"},
    "reports": {"pandas", "openpyxl", "jinja2", "matplotlib"},
    "orchestrator": {"argparse", "json", "csv", "pathlib", "logging"},
}


def top_import(name: str) -> str:
    return name.split(".", 1)[0]


def imports_for_file(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text())
    except SyntaxError:
        return set()
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(top_import(alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(top_import(node.module))
    return imports


def classify(module: str) -> str:
    if module in sys.stdlib_module_names:
        return "stdlib"
    for stage, hints in STAGE_HINTS.items():
        if module in hints:
            return stage
    return "shared_or_unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description="Inventory Python imports and dependency files.")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)

    rows: list[dict] = []
    by_module: dict[str, set[str]] = {}
    for py in sorted(root.rglob("*.py")):
        if ".venv" in py.parts:
            continue
        mods = imports_for_file(py)
        for mod in sorted(mods):
            row = {
                "file": str(py.relative_to(root)),
                "module": mod,
                "classification": classify(mod),
                "is_stdlib": str(mod in sys.stdlib_module_names).lower(),
            }
            rows.append(row)
            by_module.setdefault(mod, set()).add(row["file"])

    dep_files = []
    for pattern in ("requirements.txt", "pyproject.toml", "environment.yml", "*.sh"):
        for path in sorted(root.rglob(pattern)):
            if ".venv" not in path.parts:
                dep_files.append(str(path.relative_to(root)))

    write_csv(root / "results/setup/import_inventory.csv", rows)
    write_json(root / "results/setup/import_inventory.json", {
        mod: sorted(files) for mod, files in sorted(by_module.items())
    })
    report = root / "results/setup/dependency_report.md"
    with report.open("w") as handle:
        handle.write("# Dependency Report\n\n")
        handle.write(f"Scanned root: `{root}`\n\n")
        handle.write("## Non-stdlib Imports\n\n")
        for mod in sorted(m for m in by_module if m not in sys.stdlib_module_names):
            handle.write(f"- `{mod}`: {classify(mod)} ({len(by_module[mod])} files)\n")
        handle.write("\n## Dependency/Launcher Files\n\n")
        for dep in dep_files:
            handle.write(f"- `{dep}`\n")
        handle.write("\nSee `uv_environments.toml` for the stage-isolated environment plan.\n")
    print(f"wrote {report.relative_to(root)}")


if __name__ == "__main__":
    main()

