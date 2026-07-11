"""Command-line entrypoints."""
from __future__ import annotations

from pathlib import Path

import click
import pandas as pd

from .adapters.protenix_real import RealProtenix
from .adapters.soluble_mpnn_real import RealSolubleMPNN
from .classifier.model import EarlyTerminationClassifier
from .classifier.model import train_classifier as fit_early_termination_classifier
from .io.target import load_target
from .orchestrator import HallucinationConfig, Hallucinator, write_trajectory_table


@click.command()
@click.option("--target", "target_path", type=click.Path(exists=True), required=True)
@click.option(
    "--protenix-weights",
    "protenix_weights",
    type=click.Path(exists=True),
    required=True,
    help="Path to a Protenix checkpoint (e.g. protenix_mini_default_v0.5.0).",
)
@click.option(
    "--proteinmpnn-repo",
    "proteinmpnn_repo",
    type=click.Path(exists=True),
    default="third_party/ProteinMPNN",
    show_default=True,
)
@click.option("--n-designs", type=int, default=4, show_default=True)
@click.option(
    "--binder-length",
    type=click.IntRange(min=10, max=50),
    default=50,
    show_default=True,
    help="Binder length in residues (capped at 50).",
)
@click.option("--out", "out_dir", type=click.Path(), default="outputs/run", show_default=True)
@click.option("--classifier", "classifier_path", type=click.Path(), default=None)
@click.option("--device", default="cuda", show_default=True)
@click.option("--seed", type=int, default=0)
@click.option("--success-iptm", type=float, default=0.8, show_default=True,
              help="Minimum final ipTM for a design to be marked passing.")
@click.option("--success-plddt", type=float, default=80.0, show_default=True,
              help="Minimum final binder mean pLDDT (0-100) to pass.")
@click.option("--success-ipsae", type=float, default=0.8, show_default=True,
              help="Minimum final binder<->target ipSAE (0-1) to pass.")
def hallucinate(
    target_path: str,
    protenix_weights: str,
    proteinmpnn_repo: str,
    n_designs: int,
    binder_length: int,
    out_dir: str,
    classifier_path: str | None,
    device: str,
    seed: int,
    success_iptm: float,
    success_plddt: float,
    success_ipsae: float,
) -> None:
    """Run N hallucination trajectories against a target."""
    target = load_target(target_path)

    predictor = RealProtenix(weights_path=protenix_weights, device=device)
    oracle = RealSolubleMPNN(proteinmpnn_repo=proteinmpnn_repo, device=device)

    classifier = (
        EarlyTerminationClassifier.load(classifier_path) if classifier_path else None
    )

    cfg = HallucinationConfig(binder_length=binder_length, seed=seed)
    h = Hallucinator(predictor, oracle, target, cfg, classifier=classifier)

    def _passes(rec) -> bool:
        return (
            rec.final_iptm >= success_iptm
            and rec.final_plddt >= success_plddt
            and rec.final_ipsae >= success_ipsae
        )

    records = []
    for i in range(n_designs):
        click.echo(f"[design {i}] starting...")
        rec = h.run(design_id=i)
        passed = _passes(rec)
        click.echo(
            f"[design {i}] {'PASS' if passed else 'fail'} — "
            f"seq={rec.final_sequence[:20]}... "
            f"iptm={rec.final_iptm:.3f} "
            f"plddt={rec.final_plddt:.1f} "
            f"ipsae={rec.final_ipsae:.3f} "
            f"loss={rec.final_loss:.3f} "
            f"early_term={rec.early_terminated}"
        )
        records.append(rec)

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_trajectory_table(records, out / "trajectories.parquet")

    def _fasta_header(r) -> str:
        return (
            f">design_{r.design_id} "
            f"iptm={r.final_iptm:.3f} "
            f"plddt={r.final_plddt:.1f} "
            f"ipsae={r.final_ipsae:.3f} "
            f"loss={r.final_loss:.3f}"
        )

    with (out / "designs.fasta").open("w") as f:
        for r in records:
            f.write(_fasta_header(r) + "\n")
            f.write(r.final_sequence + "\n")

    passing = [r for r in records if _passes(r)]
    with (out / "passes.fasta").open("w") as f:
        for r in passing:
            f.write(_fasta_header(r) + "\n")
            f.write(r.final_sequence + "\n")

    click.echo(
        f"summary: {len(passing)}/{len(records)} designs pass thresholds "
        f"(iptm>={success_iptm}, plddt>={success_plddt}, ipsae>={success_ipsae})"
    )
    click.echo(f"wrote {out}/trajectories.parquet, {out}/designs.fasta, {out}/passes.fasta")


@click.command()
@click.option("--trajectories", "traj_path", type=click.Path(exists=True), required=True)
@click.option("--out", "out_path", type=click.Path(), default="outputs/classifier.joblib", show_default=True)
@click.option("--success-iptm", type=float, default=0.7, show_default=True)
@click.option(
    "--snapshot-step",
    type=int,
    default=60,
    show_default=True,
    help="Trajectory snapshot step to train on; should match classifier_check_step.",
)
def train_classifier_cmd(
    traj_path: str,
    out_path: str,
    success_iptm: float,
    snapshot_step: int,
) -> None:
    """Train the early-termination classifier from a trajectories.parquet file.

    Labels: a design is_failure=1 if final_iptm < success_iptm.
    """
    df = pd.read_parquet(traj_path)
    if "step" not in df.columns:
        raise click.ClickException("trajectory table is missing required column 'step'")
    available_steps = sorted(int(s) for s in df["step"].dropna().unique())
    df = df[df["step"] == snapshot_step].copy()
    if df.empty:
        raise click.ClickException(
            f"no rows found for --snapshot-step {snapshot_step}; "
            f"available steps: {available_steps}"
        )
    df["is_failure"] = (df["final_iptm"] < success_iptm).astype(int)
    clf = fit_early_termination_classifier(df)
    clf.save(out_path)
    click.echo(
        f"trained classifier from step {snapshot_step} saved to {out_path}; "
        f"threshold={clf.threshold:.4f}"
    )


train_classifier = train_classifier_cmd
