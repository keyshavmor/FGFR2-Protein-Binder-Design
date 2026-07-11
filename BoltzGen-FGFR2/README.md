# BoltzGen FGFR2 Binder Design Workspace

This directory is the maintained BoltzGen workspace for the FGFR2 binder-design
track. It contains the target structures, BoltzGen design specification, local
CUDA run wrappers, checkpoint layout, completed run outputs, and monitoring
artifacts for reproducible local execution.

The workspace is intentionally independent of the older hard-coded SLURM
submission scripts. Every run script executes directly on a local CUDA device
through the conda environment at:

```text
/home/mandalorian/anaconda3/envs/boltzgen
```

## Competitive Status

BoltzGen is the current result-complete baseline in this repository. It has
completed real local CUDA runs at three scales:

| Run | Requested designs | Final selected | Status |
| --- | ---: | ---: | --- |
| `smoke_run` | 10 | 2 | complete |
| `run50` | 50 | 5 | complete |
| `run500` | 500 | 20 | complete |

Compared with NoWhey, this pipeline is less explicitly selectivity-aware
against FGFR1, but it is currently more competitive as an actual submitted
candidate-generation workflow because its real ranked design tables and final
CIF outputs already exist.

## Design Philosophy

BoltzGen follows an integrated generative-design philosophy: let one upstream
model stack generate candidate binders, inverse-fold/refold them, apply its
native quality filters, and rank the best candidates. It is compact,
operationally simple, and well suited for producing a ranked design set quickly.

NoWhey, by contrast, splits the problem into smaller blocks and adds an
explicit FGFR1 counter-screen. Use BoltzGen as the completed benchmark; use
NoWhey when the priority is a more inspectable selectivity funnel.

## Pipeline Overview

The command flow follows the upstream BoltzGen CLI from
`https://github.com/HannesStark/boltzgen`:

```text
design.yaml + 1DJS.cif
  -> boltzgen check
  -> boltzgen run --protocol protein-anything
  -> inverse folding, folding, filtering, ranking
  -> final_ranked_designs/
```

Supported BoltzGen commands:

- `boltzgen check design.yaml`
- `boltzgen run design.yaml --output <dir> --protocol protein-anything ...`
- `boltzgen run design.yaml --steps filtering --output <dir> ...`
- `boltzgen merge <run_a> <run_b> ... --output <merged_dir>`

## Workspace Layout

```text
BoltzGen-FGFR2/
|-- design.yaml                 # BoltzGen design specification
|-- 1DJS.cif                    # FGFR2 target structure used by design.yaml
|-- 1DJS.pdb                    # FGFR2 reference PDB copy
|-- 1EVT.pdb                    # FGFR1/off-target reference context
|-- checkpoints/boltzgen-1/     # local BoltzGen model checkpoints
|-- envs/boltzgen.yml           # exported conda environment used by scripts
|-- scripts/
|   |-- boltzgen_env.sh         # shared conda, CUDA, artifact, log helpers
|   |-- smoke_submit.sh         # 10-design smoke profile
|   |-- run50_submit.sh         # 50-design profile
|   |-- run500_submit.sh        # 500-design profile
|   `-- prod_submit.sh          # 1000-design production profile
|-- smoke_run/                  # completed 10-design result
|-- run50/                      # completed 50-design result
|-- run500/                     # completed 500-design result
`-- check_out/                  # dry-run and setup-validation artifacts
```

## Design Contract

The active BoltzGen input file is `design.yaml`:

```yaml
entities:
  - protein:
      id: C
      sequence: 30..50

  - file:
      path: 1DJS.cif
      include:
        - chain:
            id: A
      binding_types:
        - chain:
            id: A
            binding: 199,201,203
```

This means the BoltzGen track designs a 30-50 residue protein binder against
chain A of FGFR2 structure `1DJS.cif`, with binding residues 199, 201, and 203
specified in the design file.

## Environment

The exact conda environment used by the run scripts has been exported to:

```text
envs/boltzgen.yml
```

All profile scripts source `scripts/boltzgen_env.sh`. That helper:

- activates the BoltzGen conda environment;
- verifies that the `boltzgen` command is available;
- checks CUDA availability unless `REQUIRE_CUDA=0`;
- extends `LD_LIBRARY_PATH` for bundled NVIDIA and `cuequivariance_ops` libs;
- resolves local checkpoints and molecule data;
- writes logs and progress CSV snapshots;
- supports dry runs that validate setup without launching the heavy pipeline.

Default environment variables:

```bash
CONDA_ROOT=/home/mandalorian/anaconda3
CONDA_ENV_NAME=boltzgen
CONDA_ENV_PREFIX=/home/mandalorian/anaconda3/envs/boltzgen
CUDA_VISIBLE_DEVICES=0
BOLTZGEN_DEVICES=1
REQUIRE_CUDA=1
PROGRESS_INTERVAL=60
HF_HUB_OFFLINE=1
HF_DATASETS_OFFLINE=1
```

`CONDA_ENV_PREFIX` can be set to an explicit environment path if the conda env
lives somewhere else. `CUDA_VISIBLE_DEVICES=0` selects the first local GPU by
default.

### Recreate the Conda Environment

The exported file was generated from the environment used by the scripts:

```bash
/home/mandalorian/anaconda3/bin/conda env export \
  --prefix /home/mandalorian/anaconda3/envs/boltzgen \
  --file envs/boltzgen.yml
```

To recreate it at the same default path on this machine:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/BoltzGen-FGFR2
/home/mandalorian/anaconda3/bin/conda env create -f envs/boltzgen.yml
```

The YAML includes a final `prefix:` entry because it is an exact export from the
current environment. For a different machine or alternate install location,
create the environment at your chosen path and point the scripts at it:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/BoltzGen-FGFR2

# Option A: edit/remove the final prefix line first, then create by name.
conda env create -f envs/boltzgen.yml

# Option B: create at an explicit path and pass that path to the run scripts.
conda env create --prefix /path/to/boltzgen -f envs/boltzgen.yml
CONDA_ENV_PREFIX=/path/to/boltzgen bash scripts/smoke_submit.sh
```

After activation, this sanity check should find the BoltzGen CLI:

```bash
source /home/mandalorian/anaconda3/etc/profile.d/conda.sh
conda activate /home/mandalorian/anaconda3/envs/boltzgen
which boltzgen
boltzgen --help
```

## Local Artifacts

The scripts run BoltzGen in local/offline artifact mode by default. They pass
local checkpoint and molecule-data paths explicitly instead of relying on
`huggingface:` artifact resolution at runtime.

Default search roots:

```text
checkpoints/boltzgen-1/
checkpoints/inference-data/
.cache/boltzgen/
```

Required/default artifacts:

```text
boltzgen1_diverse.ckpt
boltzgen1_adherence.ckpt
boltzgen1_ifold.ckpt
boltz2_conf_final.ckpt
boltz2_aff.ckpt
mols.zip
```

Observed local checkpoint storage:

| File | Approximate size |
| --- | ---: |
| `checkpoints/boltzgen-1/boltzgen1_diverse.ckpt` | 1.9 GB |
| `checkpoints/boltzgen-1/boltzgen1_adherence.ckpt` | 1.9 GB |
| `checkpoints/boltzgen-1/boltzgen1_ifold.ckpt` | 13 MB |
| `checkpoints/boltzgen-1/boltz2_conf_final.ckpt` | 2.1 GB |
| `checkpoints/boltzgen-1/boltz2_aff.ckpt` | 2.1 GB |
| `checkpoints/boltzgen-1/` total | 7.5 GB |

`boltzgen1_adherence.ckpt` is optional for wrapper startup. If only one design
checkpoint is present, the scripts pass that checkpoint to BoltzGen for all
designs. The inverse-fold, folding, affinity, and molecule artifacts are
required for a full real run.

## Run Profiles

All profiles use `--protocol protein-anything`, `--devices 1`, and local
checkpoint/data files resolved from this workspace.

| Script | Designs | Budget | Reuse existing work |
| --- | ---: | ---: | --- |
| `scripts/smoke_submit.sh` | 10 | 2 | no |
| `scripts/run50_submit.sh` | 50 | 5 | yes |
| `scripts/run500_submit.sh` | 500 | 20 | yes |
| `scripts/prod_submit.sh` | 1000 | 30 | yes |

## Measured Runtime And VRAM

The available real timing evidence is from local CUDA runs on an
`NVIDIA GeForce RTX 3090` with `24 GB` VRAM. The logs confirm the GPU and
successful CUDA execution, but they do not sample peak VRAM usage. Treat
`24 GB` as the known-good local target, not as a proven lower bound. Running on
`16 GB` may work for smaller profiles, but it has not been validated in this
checkout.

| Run/profile | Evidence | Requested designs | Final selected | Wall time |
| --- | --- | ---: | ---: | ---: |
| real smoke after local artifact fix | `check_out/smoke_real_after_moldir_fix/` | 10 | 2 | 9m30s |
| `run50` | final results present, timing log/progress history not retained | 50 | 5 | not measured here |
| `run500` | `run500/logs/run500.log` and `run500/progress/progress_history.csv` | 500 | 20 | 4h41m |

Measured stage breakdown:

| Stage | Smoke 10 designs | Run500 500 designs |
| --- | ---: | ---: |
| design | 3m07s | 58m45s |
| inverse folding | 11s | 3m22s |
| folding | 3m57s | 2h42m49s |
| design folding | 1m38s | 51m24s |
| analysis | 22s | 4m24s |
| filtering | 13s | 13s |

Validate command construction without running BoltzGen:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/BoltzGen-FGFR2
DRY_RUN=1 OUTDIR="$PWD/check_out/dry_runs/smoke" bash scripts/smoke_submit.sh
```

Run the local CUDA smoke profile:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/BoltzGen-FGFR2
bash scripts/smoke_submit.sh
```

Scale up after the smoke run looks correct:

```bash
bash scripts/run50_submit.sh
bash scripts/run500_submit.sh
bash scripts/prod_submit.sh
```

Use another GPU or output directory:

```bash
CUDA_VISIBLE_DEVICES=1 \
OUTDIR="$PWD/my_run" \
bash scripts/run50_submit.sh
```

## Monitoring and Outputs

Each profile writes logs and monitoring CSVs under its `OUTDIR`.

For the smoke profile:

```text
smoke_run/logs/smoke.log
smoke_run/progress/progress_latest.csv
smoke_run/progress/progress_history.csv
```

Watch a running profile:

```bash
tail -f smoke_run/logs/smoke.log
```

The progress CSVs track:

- current status;
- run name;
- output directory;
- requested number of designs and budget;
- raw, inverse-folded, refolded, and final CIF counts;
- row counts for `all_designs_metrics.csv` and `final_designs_metrics_<budget>.csv`;
- latest metrics path;
- log file path.

Canonical BoltzGen outputs remain under:

```text
<OUTDIR>/run/final_ranked_designs/all_designs_metrics.csv
<OUTDIR>/run/final_ranked_designs/final_designs_metrics_<budget>.csv
<OUTDIR>/run/final_ranked_designs/final_<budget>_designs/
```

When final metrics become available, the helper also copies the latest metrics
tables into:

```text
<OUTDIR>/progress/all_designs_metrics_latest.csv
<OUTDIR>/progress/final_designs_metrics_latest.csv
```

## Completed Results

This workspace includes three completed BoltzGen result sets:

| Run | `all_designs_metrics.csv` rows | Final table | Final selected designs |
| --- | ---: | --- | ---: |
| `smoke_run` | 10 | `final_designs_metrics_2.csv` | 2 |
| `run50` | 50 | `final_designs_metrics_5.csv` | 5 |
| `run500` | 500 | `final_designs_metrics_20.csv` | 20 |

Top 5 candidates from `run500/run/final_ranked_designs/final_designs_metrics_20.csv`:

| Rank | design_id | design_to_target_iptm | min_design_to_target_pae | design_ptm | quality_score |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | design_302 | 0.64289 | 3.20298 | 0.84502 | 1.00000 |
| 2 | design_271 | 0.71772 | 3.02546 | 0.82535 | 0.99799 |
| 3 | design_222 | 0.63514 | 4.26543 | 0.86001 | 0.99599 |
| 4 | design_009 | 0.63092 | 3.72770 | 0.83336 | 0.99399 |
| 5 | design_125 | 0.66216 | 3.54006 | 0.82825 | 0.99198 |

These scores are computational ranking metrics for triage. They are not
measured binding, selectivity, KD, IC50, or experimental validation.

## Overrides

All run scripts accept environment-variable overrides:

- `WORKDIR`: workspace root or alternate working directory.
- `DESIGN_SPEC`: design YAML to run.
- `OUTDIR`: output root for that profile.
- `BOLTZGEN_CACHE_DIR`: model/data cache directory.
- `BOLTZGEN_CHECKPOINT_DIR`: local root containing downloaded BoltzGen artifacts.
- `BOLTZGEN_MODEL_DIR`: local model checkpoint directory.
- `BOLTZGEN_DATA_DIR`: local molecule-data directory.
- `BOLTZGEN_DESIGN_CHECKPOINTS`: whitespace-separated local design checkpoint paths.
- `BOLTZGEN_DESIGN_DIVERSE_CHECKPOINT`: explicit `boltzgen1_diverse.ckpt`.
- `BOLTZGEN_DESIGN_ADHERENCE_CHECKPOINT`: explicit `boltzgen1_adherence.ckpt`.
- `BOLTZGEN_INVERSE_FOLD_CHECKPOINT`: explicit `boltzgen1_ifold.ckpt`.
- `BOLTZGEN_FOLDING_CHECKPOINT`: explicit `boltz2_conf_final.ckpt`.
- `BOLTZGEN_AFFINITY_CHECKPOINT`: explicit `boltz2_aff.ckpt`.
- `BOLTZGEN_MOLDIR`: explicit `mols.zip` path or molecule directory.
- `CONDA_ROOT`: Anaconda installation root.
- `CONDA_ENV_NAME`: conda environment name.
- `CONDA_ENV_PREFIX`: explicit conda environment path.
- `CUDA_VISIBLE_DEVICES`: local CUDA device selection.
- `BOLTZGEN_DEVICES`: value passed to `boltzgen run --devices`.
- `REQUIRE_CUDA=0`: allow running without failing when CUDA is unavailable.
- `PROGRESS_INTERVAL`: progress CSV update interval in seconds.
- `DRY_RUN=1`: validate only; do not execute `boltzgen run`.
- `LOG_DIR`, `LOG_FILE`, `PROGRESS_DIR`: custom monitoring artifact locations.

Example:

```bash
CUDA_VISIBLE_DEVICES=0 \
OUTDIR=/tmp/boltzgen-fgfr2-smoke \
BOLTZGEN_CACHE_DIR=/tmp/boltzgen-cache \
PROGRESS_INTERVAL=30 \
bash scripts/smoke_submit.sh
```

## Verification Status

Wrapper checks already performed:

- `bash -n` syntax validation for the run wrappers.
- `DRY_RUN=1` smoke validation.
- Real CUDA smoke run in `check_out/smoke_real_after_moldir_fix/`.

The real smoke run generated 10 raw designs, completed all six pipeline steps,
wrote `final_designs_metrics_2.csv`, and selected 2 final designs. The latest
progress CSV ended with `status=completed`.

Downloaded/verified local artifacts currently available:

- `checkpoints/boltzgen-1/boltzgen1_diverse.ckpt`
- `checkpoints/boltzgen-1/boltzgen1_adherence.ckpt`
- `checkpoints/boltzgen-1/boltzgen1_ifold.ckpt`
- `checkpoints/boltzgen-1/boltz2_conf_final.ckpt`
- `checkpoints/boltzgen-1/boltz2_aff.ckpt`
- `.cache/boltzgen/datasets--boltzgen--inference-data/.../mols.zip`

The optional `boltzgen1_structuretrained_small.ckpt` is not downloaded. The
root filesystem had only about 1.4 GB free after the required/default
checkpoints were staged, while that optional checkpoint is about 2.2 GB.

## Notes

- There are no `#SBATCH`, `sbatch`, `srun`, or SLURM requirements in these run
  scripts.
- The scripts fail before real execution if CUDA is unavailable, unless
  `REQUIRE_CUDA=0` is set.
- The removed `chong_wei_code/` directory contained the older hard-coded SLURM
  version. Its completed smoke and run50 results were duplicated here.
