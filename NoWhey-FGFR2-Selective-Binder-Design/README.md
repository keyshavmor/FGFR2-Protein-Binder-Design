# NoWhey FGFR2 Selective Binder Design

This folder contains the NoWhey FGFR2-vs-FGFR1 selective binder design track.
The maintained runnable workflow is the conda-isolated pipeline under
`nowhey/`. The broader inherited package code remains available for Protenix
and differentiable-design experiments.

## Current Status

NoWhey is now correctly set up as a runnable, conda-isolated pipeline, but it
has not yet produced a real full-model ranked candidate set equivalent to the
completed BoltzGen `run500` results.

| Area | Status |
| --- | --- |
| renamed project folder and launcher scripts | complete |
| `nowhey-*` conda environment YAMLs | complete |
| local `nowhey-*` conda environments under `~/anaconda3/envs` | complete |
| model/source preflight | `13 passed, 0 failed` |
| dry-run launcher validation | passed |
| real RFdiffusion -> ProteinMPNN -> ColabFold production run | still to run |

The operational README is:

```text
nowhey/README.md
```

The older package code uses Protenix as the structure-prediction evaluator,
SolubleMPNN as an inverse-folding oracle, simplex-projected PSSM optimization,
structure-informed reseeding, and an optional trajectory classifier for early
termination.

The code is packaged as `protein-design` and exposes three command-line tools:

- `pd-hallucinate`: run binder design trajectories against a target YAML.
- `pd-train-classifier`: train the early-termination classifier from trajectory tables.
- `pd-target-from-pdb`: build a target YAML from a PDB/mmCIF chain.

For this checkout, `nowhey/run_nowhey_conda_pipeline.sh` is the canonical
launcher. It uses the same first-stage receptor inputs as `../BoltzGen-FGFR2`
and then runs hotspot discovery, RFdiffusion, ProteinMPNN, ColabFold, FGFR1
counter-screening, ranking, and packet export.

## Runtime And VRAM Status

NoWhey has not yet completed a real full-model production run in this checkout,
so its wall times are estimates rather than measured results. The environment
and model-load preflight passed, which means the pieces load, but it does not
prove production runtime.

For a sequential local GPU run, plan around a `24 GB` CUDA GPU. Smaller stages
can run with less memory, but ColabFold/AF2-Multimer and RFdiffusion are the
practical GPU drivers.

| Profile | Status | Practical VRAM target | Estimated wall time |
| --- | --- | --- | ---: |
| 100 RFdiffusion backbones, 4 MPNN seq/backbone, 150 FGFR2 and 50 FGFR1 ColabFold budget | estimate only | 24 GB recommended | 6-12h |
| 200 RFdiffusion backbones, 4 MPNN seq/backbone, 250 FGFR2 and 75-100 FGFR1 ColabFold budget | estimate only | 24 GB recommended | 9-18h |
| 500 RFdiffusion backbones, 4 MPNN seq/backbone, 400 FGFR2 and 150 FGFR1 ColabFold budget | estimate only | 24 GB recommended | 20-36h |

Detailed per-stage VRAM guidance is maintained in `nowhey/README.md`; broader
planning ranges are in `nowhey/docs/RUNTIME_ESTIMATES.md`.

Real Protenix runs require a CUDA GPU. CPU is enough for most unit tests and for
building target YAML files.

## Repository Layout

```text
NoWhey-FGFR2-Selective-Binder-Design/
|-- pyproject.toml                 # package metadata, dependencies, console scripts
|-- uv.lock                        # UV lock file
|-- configs/                       # example target specifications
|   |-- 1djs.yaml
|   `-- 2lgv.yaml
|-- data/templates/2lgv.pdb        # reference template PDB
|-- docs/BUILD_NOTES.md            # implementation notes and cluster observations
|-- nowhey/                        # FGFR2/FGFR1 selective binder pipeline
|-- scripts/                       # Slurm and smoke-test launchers
|-- src/protein_design/            # Python package
`-- tests/                         # unit tests and optional integration tests
```

## NoWhey FGFR2/FGFR1 Selective Binder Pipeline

The NoWhey pipeline lives in `nowhey/` and follows this route:

```text
FGFR2/FGFR1 receptor preparation
-> structural alignment and selective hotspot discovery
-> RFdiffusion hotspot-guided backbones
-> ProteinMPNN sequences
-> ColabFold/AF2-Multimer positive FGFR2 scoring
-> official/fallback ipSAE and contact metrics
-> FGFR1 negative counter-screen
-> top-50 wet-lab packet
```

Validate the non-GPU setup and generate command/report artifacts:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash run_nowhey_conda_pipeline.sh --clean-results --dry-run --skip-conda
```

Smoke-test the full stage-to-stage contract without downloading models:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash run_nowhey_conda_pipeline.sh --clean-results --smoke --skip-conda --num-backbones 1 --mpnn-seqs-per-backbone 2 --fgfr2-score-budget 2 --fgfr1-score-budget 2 --top-n 2
```

For a full GPU run, install the required external repositories/checkpoints under
`nowhey/external/` and model files under `nowhey/model_store/`, create the conda
environments from `nowhey/conda_envs/*.yml`, and omit `--dry-run`/`--smoke`.
Missing required tools stop the pipeline with exact instructions in
`nowhey/results/setup/` or the relevant stage folder.

NoWhey also includes smoke tests:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash tests/dry_run_nowhey_conda_pipeline.sh
bash tests/smoke_nowhey_conda_pipeline.sh
```

The finished top-50 packet writes per-design FASTA files, PyMOL scripts, and
JSONL logs with key FGFR2/FGFR1 metrics.

During a run, watch the single top-level progress log:

```bash
tail -f logs/pipeline_progress_latest.log
```

For strict per-stage environment isolation, use the task-specific launchers:

```bash
bash launchers/00_prepare_inputs.sh
bash launchers/01_hotspots.sh
bash launchers/02_rfdiffusion.sh
bash launchers/03_proteinmpnn.sh
bash launchers/04_colabfold_fgfr2.sh
bash launchers/05_colabfold_fgfr1.sh
bash launchers/06_rank_export.sh
```

Important external assets are expected at runtime:

- Protenix package and checkpoint, usually cached under `.protenix_cache/checkpoint/`.
- ProteinMPNN repository at `third_party/ProteinMPNN`, including
  `soluble_model_weights/v_48_020.pt`.

`third_party/ProteinMPNN` is not present in this checkout, so install or clone it
before running SolubleMPNN-backed design jobs.

## Environment Setup With UV

Create the local environment:

```bash
cd /path/to/protein_design
uv python install 3.11
uv sync --extra dev
source .venv/bin/activate
```

Install the real model dependencies:

```bash
mkdir -p third_party
git clone https://github.com/dauparas/ProteinMPNN.git third_party/ProteinMPNN
uv pip install "git+https://github.com/bytedance/Protenix.git"
```

For GPU jobs, use project-local caches so large model downloads and compiled
extensions stay inside the workspace:

```bash
export PROTENIX_ROOT_DIR="$PWD/.protenix_cache"
export TORCH_EXTENSIONS_DIR="$PWD/.torch_ext"
```

The CLI requires `--protenix-weights` to point at an existing checkpoint file.
The Slurm scripts expect:

```text
.protenix_cache/checkpoint/protenix_mini_default_v0.5.0.pt
```

If the checkpoint has not been downloaded yet, initialize Protenix once on a GPU
node with the Python adapter or one of the Protenix smoke scripts.

## Environment Setup With Anaconda

Create and activate a Conda environment:

```bash
cd /path/to/protein_design
conda create -n protein-design python=3.11
conda activate protein-design
```

Install PyTorch. Pick the CUDA build that matches the cluster/driver. For many
CUDA 12 clusters this is a reasonable starting point:

```bash
conda install pytorch pytorch-cuda=12.1 -c pytorch -c nvidia
```

Install this project and development tools:

```bash
python -m pip install -U pip
python -m pip install -e ".[dev]"
```

Install the real model dependencies:

```bash
mkdir -p third_party
git clone https://github.com/dauparas/ProteinMPNN.git third_party/ProteinMPNN
python -m pip install "git+https://github.com/bytedance/Protenix.git"
```

Then set the same cache variables for GPU runs:

```bash
export PROTENIX_ROOT_DIR="$PWD/.protenix_cache"
export TORCH_EXTENSIONS_DIR="$PWD/.torch_ext"
```

## Launching Scripts

Run the unit tests:

```bash
pytest
```

The SolubleMPNN integration tests are skipped automatically if
`third_party/ProteinMPNN/soluble_model_weights/v_48_020.pt` is missing.

Build a target YAML from a PDB or mmCIF:

```bash
pd-target-from-pdb input.pdb \
  --chain A \
  --name my_target \
  --epitope 25:38:2.0 \
  --hidden 39:48:0.0 \
  --ion Zn:2:40,43,45,48 \
  --binder-length 20:50 \
  --out configs/my_target.yaml
```

Run a design job directly on a GPU machine:

```bash
pd-hallucinate \
  --target configs/2lgv.yaml \
  --protenix-weights .protenix_cache/checkpoint/protenix_mini_default_v0.5.0.pt \
  --proteinmpnn-repo third_party/ProteinMPNN \
  --n-designs 4 \
  --binder-length 50 \
  --out outputs/run \
  --device cuda \
  --seed 42
```

On the LRZ Slurm cluster, submit the provided scripts:

```bash
sbatch scripts/smoke_gpu.sbatch
sbatch scripts/smoke_real_protenix.sbatch
sbatch scripts/smoke_e2e.sbatch
sbatch scripts/run_design.sbatch
```

`scripts/run_design.sbatch` accepts simple environment overrides:

```bash
sbatch --export=TARGET=configs/2lgv.yaml,N_DESIGNS=8,BINDER_LENGTH=50,SEED=123 scripts/run_design.sbatch
```

Train and reuse the early-termination classifier:

```bash
pd-train-classifier \
  --trajectories outputs/run/trajectories.parquet \
  --out outputs/classifier.joblib \
  --success-iptm 0.7 \
  --snapshot-step 60

pd-hallucinate \
  --target configs/2lgv.yaml \
  --protenix-weights .protenix_cache/checkpoint/protenix_mini_default_v0.5.0.pt \
  --proteinmpnn-repo third_party/ProteinMPNN \
  --classifier outputs/classifier.joblib \
  --out outputs/run_with_classifier
```

Outputs from `pd-hallucinate`:

- `designs.fasta`: final argmax binder sequence for every trajectory.
- `passes.fasta`: sequences passing the chosen ipTM, pLDDT, and ipSAE thresholds.
- `trajectories.parquet`: scalar trajectory snapshots used for analysis and classifier training.

By default, each trajectory returns the best Protenix-metric-scored state observed during
the run, not blindly the last optimizer state. This is intentional because Protenix is
a black-box evaluator in this pipeline and the last inverse-folding update is not
guaranteed to be the best structural candidate.

## What The Code Does

The user-facing design loop is in `src/protein_design/orchestrator.py`.

1. A target YAML is loaded into `TargetSpec`.
2. A binder PSSM of shape `(binder_length, 20)` is initialized uniformly.
3. Cysteine is masked out, so optimization happens over 19 amino acids.
4. The current PSSM is argmaxed to a binder sequence for Protenix.
5. Protenix predicts the target-binder complex and returns backbone coordinates,
   ipTM, pLDDT, PAE, and target/binder slices.
6. SolubleMPNN scores the predicted binder backbone and returns per-residue
   amino-acid log-probabilities.
7. The composite loss is evaluated and backpropagated into the PSSM.
8. `SimplexAGD` updates the PSSM and projects every residue distribution back
   onto the probability simplex.
9. During the soft phase, the PSSM can be reseeded from SolubleMPNN every 20 steps.
10. Optional classifier checks at step 60 can stop trajectories predicted to fail.
11. The best observed state is selected using detached Protenix-derived metrics:
    ipTM, ipSAE, binder pLDDT, contact quality, and interface PAE.
12. The selected PSSM is converted to an argmax sequence and written to FASTA.

The default optimization schedule has three phases:

| Phase | Steps | Learning rate | Extra operation |
|---|---:|---:|---|
| soft | 100 | 0.10 | soft PSSM optimization |
| sharpen | 50 | 0.05 | logarithmic sharpening with beta 2 |
| refine | 15 | 0.02 | logarithmic sharpening with beta 4 |

The loss components are:

- `iptm`: maximize Protenix interface predicted TM score.
- `plddt`: maximize binder mean pLDDT.
- `pae`: minimize binder-target PAE block.
- `contact`: encourage target residues with high contact weights to contact the binder.
- `ipsae`: maximize interface predicted SAE-style score.
- `ipfn`: inverse-folding negative log likelihood from SolubleMPNN.

With the current real adapter, Protenix is deliberately run under `torch.no_grad()`.
That means ipTM, pLDDT, PAE, contact, and ipSAE act as metrics and ranking terms, but
they do not provide a gradient to the PSSM. The live gradient comes from the
SolubleMPNN inverse-folding term (`ipfn`). Keep `use_inverse_folding_loss=True` and
`LossWeights.ipfn > 0` for real Protenix runs.

Robustness checks now fail fast on common setup mistakes:

- `binder_length` must fall inside the target YAML `binder_length_range`.
- Contact-weight ranges must be valid 1-indexed ranges inside the target sequence.
- Ion coordinating positions must also lie inside the target sequence.
- `pd-train-classifier` trains on an explicit `--snapshot-step` instead of guessing
  from the table.

## Targets And Contact Weights

Target files live in `configs/`.

`configs/2lgv.yaml` describes the RBX1 RING domain target, includes three zinc ions,
and uses per-residue contact weights:

- `2.0`: preferred epitope/contact regions.
- `1.0`: neutral surface.
- `0.0`: excluded regions such as the linker, buried zinc-coordinating residues, or
  off-target faces.

`configs/1djs.yaml` is a simpler target with default weight `1.0` across the chain.

The loader expands either an explicit list of weights or a compact YAML form:

```yaml
contact_weights:
  default: 1.0
  ranges:
    - {start: 31, end: 50, weight: 2.0}
```

Positions in the YAML are 1-indexed sequence positions, not Python indices.

## Models Used

| Model/component | Used in code | Purpose | Reference |
|---|---|---|---|
| Protenix, default `protenix_mini_default_v0.5.0` in this code | `adapters/protenix_real.py` | Frozen structure predictor for target-binder complexes; returns backbone, ipTM, pLDDT, and PAE | ByteDance AML AI4Science Team et al., Protenix technical report, bioRxiv 2025, DOI `10.1101/2025.01.08.631967`; Protenix repository: https://github.com/bytedance/Protenix |
| SolubleMPNN / ProteinMPNN `soluble_model_weights/v_48_020.pt` | `adapters/soluble_mpnn_real.py` | Frozen inverse-folding oracle; produces `(L, 20)` amino-acid log-probabilities from binder backbone coordinates | Dauparas et al., "Robust deep learning-based protein sequence design using ProteinMPNN", Science 2022, DOI `10.1126/science.add2187`; repository: https://github.com/dauparas/ProteinMPNN |
| Logistic regression | `classifier/model.py` | Optional early-termination classifier trained from trajectory snapshots | scikit-learn `LogisticRegression`; this project trains the model from local `trajectories.parquet` files |
| ipSAE metric/loss | `loss/terms.py` | Interface confidence score derived from PAE and interface residue pairs | Dunbrack, "Res ipSAE loquunt: What's wrong with AlphaFold's ipTM score and how to fix it", bioRxiv 2025, DOI `10.1101/2025.02.10.637595`; code: https://github.com/DunbrackLab/IPSAE |
| Simplex projection | `optim/simplex.py` | Keeps each PSSM row as a valid probability distribution | Wang and Carreira-Perpinan, "Projection onto the probability simplex", arXiv `1309.1541` |

Note on Protenix versions: this repository currently references
`protenix_mini_default_v0.5.0` for cost-effective hallucination loops. The upstream
Protenix project has newer v1/v2 models, but switching model names/checkpoints should
be treated as a deliberate validation task because the adapter and Slurm scripts were
written around the v0.5.0 mini checkpoint.

## Key Source Files

- `src/protein_design/cli.py`: command-line entry points.
- `src/protein_design/orchestrator.py`: main hallucination loop.
- `src/protein_design/adapters/protenix_real.py`: Protenix wrapper and output extraction.
- `src/protein_design/adapters/soluble_mpnn_real.py`: SolubleMPNN wrapper.
- `src/protein_design/loss/terms.py`: individual loss and metric terms.
- `src/protein_design/loss/composite.py`: loss weights and weighted sum.
- `src/protein_design/optim/pssm.py`: PSSM state, cysteine masking, sharpening.
- `src/protein_design/optim/agd.py`: projected accelerated gradient update.
- `src/protein_design/reseeding/loop.py`: SolubleMPNN-based PSSM reseeding.
- `src/protein_design/classifier/features.py`: trajectory features.
- `src/protein_design/classifier/model.py`: classifier training and threshold selection.
- `src/protein_design/pdb_to_target.py`: helper for target YAML creation.

## References

- ByteDance AML AI4Science Team et al. "Protenix - Advancing Structure Prediction Through a Comprehensive AlphaFold3 Reproduction." bioRxiv, 2025. https://doi.org/10.1101/2025.01.08.631967
- Zhang et al. "Protenix-v1: Toward High-Accuracy Open-Source Biomolecular Structure Prediction." bioRxiv, 2026. https://github.com/bytedance/Protenix
- Zhang et al. "Protenix-v2: Broadening the Reach of Structure Prediction and Biomolecular Design." bioRxiv, 2026. https://github.com/bytedance/Protenix
- Abramson et al. "Accurate structure prediction of biomolecular interactions with AlphaFold 3." Nature, 2024. https://doi.org/10.1038/s41586-024-07487-w
- Dauparas et al. "Robust deep learning-based protein sequence design using ProteinMPNN." Science, 2022. https://doi.org/10.1126/science.add2187
- Dunbrack. "Res ipSAE loquunt: What's wrong with AlphaFold's ipTM score and how to fix it." bioRxiv, 2025. https://doi.org/10.1101/2025.02.10.637595
- Wang and Carreira-Perpinan. "Projection onto the probability simplex: An efficient algorithm with a simple proof, and an application." arXiv, 2013. https://arxiv.org/abs/1309.1541
