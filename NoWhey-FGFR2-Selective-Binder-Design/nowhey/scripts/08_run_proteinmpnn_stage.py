#!/usr/bin/env python
"""Run ProteinMPNN sequence design or emit deterministic smoke sequences.

RFdiffusion produces mostly backbone geometry; ProteinMPNN is responsible for
assigning amino-acid sequences to generated binders.  This wrapper writes the
real ProteinMPNN command script, parses FASTA outputs when present, and supports
mock sequences for no-model smoke testing.
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

from pipeline_utils import ensure_dirs, hydrophobic_run, net_charge, project_root, write_csv, write_fasta

MPNN_FIELDS = [
    "design_id",
    "backbone_id",
    "sequence",
    "length",
    "hydrophobic_run",
    "net_charge",
    "prefilter_pass",
]


MOCK_SEQUENCES = [
    "SEEIHKEALEVATKAFHEALEAGVESVEEALLKGAEAGLKYIEEQQKK",
    "SSREEGREVADKAIELANKENLTLEEAAAALEAEGLA",
    "SKEELKELANKIASKIFKEKKLPVTTEGILKAYEEGLKEAEKKL",
]


def parse_fasta_records(path: Path) -> list[tuple[str, str]]:
    """Parse standard FASTA records from ProteinMPNN output files."""

    records: list[tuple[str, str]] = []
    header = ""
    chunks: list[str] = []
    with path.open() as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header and chunks:
                    records.append((header, "".join(chunks).replace("/", "")))
                header = line[1:]
                chunks = []
            else:
                chunks.append(line)
    if header and chunks:
        records.append((header, "".join(chunks).replace("/", "")))
    return records


def score_from_header(header: str) -> str:
    """Extract ProteinMPNN's sampled-sequence score from a FASTA header."""

    match = re.search(r"(?:^|[, ])score=([-+0-9.eE]+)", header)
    return match.group(1) if match else ""


def write_mock_sequences(root: Path, backbones: list[Path], num_per_backbone: int) -> tuple[list[dict], list[tuple[str, str]]]:
    """Create deterministic short binder sequences for smoke testing."""

    rows: list[dict] = []
    records: list[tuple[str, str]] = []
    for pdb in backbones:
        for idx in range(max(1, num_per_backbone)):
            seq = MOCK_SEQUENCES[idx % len(MOCK_SEQUENCES)]
            design_id = f"{pdb.stem}_mpnn_{idx + 1:02d}"
            row = {
                "design_id": design_id,
                "backbone_id": pdb.stem,
                "sequence": seq,
                "length": len(seq),
                "hydrophobic_run": hydrophobic_run(seq),
                "net_charge": net_charge(seq),
                "prefilter_pass": "true",
                "proteinmpnn_score": "",
                "source": "mock",
            }
            rows.append(row)
            records.append((design_id, seq))
    return rows, records


def parse_proteinmpnn_outputs(root: Path, backbones: list[Path]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Collect sampled binder sequences from ProteinMPNN FASTA outputs."""

    rows: list[dict] = []
    records: list[tuple[str, str]] = []
    seq_files = sorted((root / "results/mpnn_sequences/proteinmpnn_out/seqs").glob("*.fa"))
    by_backbone = {p.stem: p for p in backbones}
    for fasta in seq_files:
        backbone_id = fasta.stem
        for sample_idx, (header, seq) in enumerate(parse_fasta_records(fasta), start=1):
            # ProteinMPNN may include fixed target chains separated by "/".  For
            # this pipeline we keep the designed binder sequence only when the
            # output looks multi-chain; otherwise use the full sampled sequence.
            if "/" in seq:
                seq = seq.split("/")[-1]
            design_id = f"{backbone_id}_mpnn_{sample_idx:02d}"
            rows.append({
                "design_id": design_id,
                "backbone_id": backbone_id,
                "sequence": seq,
                "length": len(seq),
                "hydrophobic_run": hydrophobic_run(seq),
                "net_charge": net_charge(seq),
                "prefilter_pass": "true" if seq else "false",
                "proteinmpnn_score": score_from_header(header),
                "source": str(fasta.relative_to(root)),
                "backbone_path": str(by_backbone.get(backbone_id, Path("")).relative_to(root)) if backbone_id in by_backbone else "",
            })
            records.append((design_id, seq))
    return rows, records


def main() -> None:
    parser = argparse.ArgumentParser(description="Run or prepare ProteinMPNN sequence design.")
    parser.add_argument("--root", default=None)
    parser.add_argument("--num-seq-per-backbone", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mock", action="store_true", help="Emit deterministic sequences for smoke tests.")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    backbones = sorted((root / "results/rfdiffusion_backbones").glob("*.pdb"))
    mpnn = root / "external/ProteinMPNN/protein_mpnn_run.py"
    weights = root / "model_store/proteinmpnn/soluble_model_weights/v_48_020.pt"
    if not weights.exists():
        weights = root / "external/ProteinMPNN/soluble_model_weights/v_48_020.pt"
    run_script = root / "results/mpnn_sequences/run_proteinmpnn.sh"
    out_folder = root / "results/mpnn_sequences/proteinmpnn_out"
    run_script.write_text(
        "#!/usr/bin/env bash\nset -euo pipefail\ncd \"$(dirname \"$0\")/../..\"\n"
        "PYTHON_BIN=\"${PROTEINMPNN_PYTHON:-python}\"\n"
        "mkdir -p results/mpnn_sequences/proteinmpnn_out\n"
        "for pdb in results/rfdiffusion_backbones/*.pdb; do\n"
        "  [[ -f \"$pdb\" ]] || continue\n"
        "  \"${PYTHON_BIN}\" external/ProteinMPNN/protein_mpnn_run.py \\\n"
        "    --pdb_path \"$pdb\" \\\n"
        "    --pdb_path_chains B \\\n"
        "    --path_to_model_weights model_store/proteinmpnn \\\n"
        "    --use_soluble_model \\\n"
        "    --model_name v_48_020 \\\n"
        f"    --num_seq_per_target {args.num_seq_per_backbone} \\\n"
        "    --sampling_temp \"0.1 0.2 0.3\" \\\n"
        "    --out_folder results/mpnn_sequences/proteinmpnn_out\n"
        "done\n"
    )
    if args.mock:
        rows, records = write_mock_sequences(root, backbones, args.num_seq_per_backbone)
    elif args.dry_run or not backbones or not mpnn.exists() or not weights.exists():
        (root / "results/mpnn_sequences/PROTEINMPNN_NOT_RUN.md").write_text(
            "# ProteinMPNN Not Run\n\n"
            f"- RFdiffusion backbones found: {len(backbones)}\n"
            f"- ProteinMPNN script present: `{mpnn.exists()}`\n"
            f"- Soluble weights present: `{weights.exists()}`\n\n"
            "Install/clone ProteinMPNN and its official soluble weights, then re-run this stage.\n"
        )
        write_fasta(root / "results/mpnn_sequences/all_mpnn_sequences.fasta", [])
        write_csv(root / "results/mpnn_sequences/mpnn_sequence_scores.csv", [], fieldnames=MPNN_FIELDS)
        write_csv(root / "results/prefilter/sequence_prefilter_scores.csv", [], fieldnames=MPNN_FIELDS + ["peptide_filter_pass", "peptide_filter_reasons", "peptide_filter_warnings"])
        if not args.dry_run:
            raise SystemExit("ProteinMPNN inputs/tools are required for non-dry-run execution; see results/mpnn_sequences/PROTEINMPNN_NOT_RUN.md")
        print("ProteinMPNN not run; wrote explicit missing-tool report")
        return
    else:
        subprocess.run(["bash", str(run_script)], cwd=root, check=True)
        rows, records = parse_proteinmpnn_outputs(root, backbones)
        if not rows:
            raise SystemExit("ProteinMPNN completed but no FASTA sequences were parsed from results/mpnn_sequences/proteinmpnn_out/seqs")
    write_fasta(root / "results/mpnn_sequences/all_mpnn_sequences.fasta", records)
    write_csv(root / "results/mpnn_sequences/mpnn_sequence_scores.csv", rows, fieldnames=MPNN_FIELDS)
    write_csv(root / "results/prefilter/sequence_prefilter_scores.csv", rows, fieldnames=MPNN_FIELDS)


if __name__ == "__main__":
    main()
