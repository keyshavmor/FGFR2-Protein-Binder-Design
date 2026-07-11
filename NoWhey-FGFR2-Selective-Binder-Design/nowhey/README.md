# NoWhey FGFR2 Selective Binder Pipeline

NoWhey is the selectivity-aware design track for the Future of Health Hackathon
2026 FGFR2 binder challenge. It starts from the same receptor inputs used by
`BoltzGen-FGFR2` and then runs a modular pipeline:

```text
BoltzGen-FGFR2/1DJS.pdb + 1EVT.pdb
  -> receptor preparation and FGFR2/FGFR1 alignment
  -> selective hotspot discovery
  -> RFdiffusion hotspot-guided backbone generation
  -> ProteinMPNN binder sequence design
  -> ColabFold/AlphaFold-Multimer FGFR2 scoring
  -> FGFR1 counter-screen
  -> contact/ipSAE-like metrics
  -> ranked top candidates and wet-lab packet
```

The scientific goal is not just to make any FGFR2 binder. The challenge framing
is selective FGFR pathway modulation: generate short candidates, keep them at
10-50 residues, prefer FGFR2 hotspot/interface confidence, and penalize likely
FGFR1 off-target binding.

## Competitive Status

NoWhey is now correctly set up to work, but it is not yet at the same
competitive-result maturity as `BoltzGen-FGFR2`.

What is complete:

| Check | Status |
| --- | --- |
| conda environment YAMLs renamed and updated | complete |
| `nowhey-*` environments created under `/home/mandalorian/anaconda3/envs` | complete |
| RFdiffusion source and checkpoint load | passed |
| ProteinMPNN source and soluble weights load | passed |
| ColabFold import, params, and tiny probe output | passed |
| IPSAE bundled AF2 example | passed |
| optional Boltz import and CLI | passed |
| sequential model preflight | `13 passed, 0 failed` |
| pipeline dry-run launcher | passed |

What is not yet complete:

| Item | Status |
| --- | --- |
| real RFdiffusion backbone production run | not launched in this checkout |
| real ProteinMPNN sequence expansion from generated backbones | not launched in this checkout |
| real ColabFold FGFR2/FGFR1 scoring of NoWhey candidates | not launched in this checkout |
| real NoWhey final ranked candidate set | not yet available |

Current files in `results/` are useful for plumbing, dry-run, smoke-run, and
preflight evidence. They should not be treated as real NoWhey design results
until the full model pipeline is launched without `--dry-run`, `--smoke`, or
`--skip-conda`.

## Pipeline Philosophy

NoWhey is deliberately more modular than BoltzGen. It does not rely on a single
end-to-end generator/ranker. Instead, it makes each scientific decision visible:

| Stage | Purpose |
| --- | --- |
| receptor preparation | clean FGFR2/FGFR1 input structures |
| alignment/hotspots | identify FGFR2-biased binding regions and FGFR1 risk context |
| RFdiffusion | generate hotspot-guided binder backbones |
| ProteinMPNN | design sequences for generated backbones |
| ColabFold FGFR2 | test whether candidates keep confident FGFR2 interfaces |
| ColabFold FGFR1 | penalize plausible FGFR1 off-target binding |
| ipSAE/contact metrics | quantify interface confidence and contact geometry |
| ranking/export | produce a top candidate packet for manual/wet-lab review |

The tradeoff is speed and operational complexity. BoltzGen has already produced
real completed candidate tables; NoWhey is now technically ready but still needs
a real production run to become equally competitive on results.

## What Changed

This folder now has a canonical conda-based launcher stack:

```text
run_nowhey_conda_pipeline.sh
launchers/00_prepare_inputs.sh
launchers/01_hotspots.sh
launchers/02_rfdiffusion.sh
launchers/03_proteinmpnn.sh
launchers/04_colabfold_fgfr2.sh
launchers/05_colabfold_fgfr1.sh
launchers/06_rank_export.sh
```

Each launcher activates its own conda environment by default. For dry/smoke
tests, use `--skip-conda` so the current Python is used instead.

## Inputs

By default the first stage reads the same receptor files used by the successful
BoltzGen track:

```text
../../BoltzGen-FGFR2/1DJS.pdb
../../BoltzGen-FGFR2/1EVT.pdb
../../BoltzGen-FGFR2/1DJS.cif
```

Override this with:

```bash
bash run_nowhey_conda_pipeline.sh --boltzgen-input-root /path/to/BoltzGen-FGFR2
```

## Environment Setup

Conda YAMLs live in `conda_envs/`. They use the `nowhey-*` environment names
and are meant to be created under the normal Anaconda environment root
`~/anaconda3/envs`:

| Block | Environment file | Default env name |
| --- | --- | --- |
| orchestration/receptor prep/hotspots | `conda_envs/nowhey-orchestrator.yml` | `nowhey-orchestrator` |
| RFdiffusion backbone generation | `conda_envs/nowhey-rfdiffusion.yml` | `nowhey-rfdiffusion` |
| ProteinMPNN sequence design | `conda_envs/nowhey-proteinmpnn.yml` | `nowhey-proteinmpnn` |
| ColabFold/AF2-Multimer scoring | `conda_envs/nowhey-colabfold.yml` | `nowhey-colabfold` |
| ipSAE/contact metrics | `conda_envs/nowhey-ipsae.yml` | `nowhey-ipsae` |
| report/ranking/export | `conda_envs/nowhey-reports.yml` | `nowhey-reports` |
| optional Boltz cross-check | `conda_envs/nowhey-boltz.yml` | `nowhey-boltz` |

Create environments:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey

conda env create -f conda_envs/nowhey-orchestrator.yml
conda env create -f conda_envs/nowhey-rfdiffusion.yml
conda env create -f conda_envs/nowhey-proteinmpnn.yml
conda env create -f conda_envs/nowhey-colabfold.yml
conda env create -f conda_envs/nowhey-ipsae.yml
conda env create -f conda_envs/nowhey-reports.yml
conda env create -f conda_envs/nowhey-boltz.yml
```

The local validation pass created and tested equivalent environments under
`/home/mandalorian/anaconda3/envs`. The fragile compatibility points are pinned:
RFdiffusion uses PyTorch `2.2.1` with DGL `2.1.0+cu121`; ColabFold uses
`jax[cuda12]==0.5.3`; Boltz uses `boltz[cuda]>=2.2.1`.

## External Tools and Model Storage

Source checkouts live under:

```text
external/
```

Model/checkpoint storage lives under:

```text
model_store/
|-- rfdiffusion/
|-- proteinmpnn/
|-- colabfold/
|-- ipsae/
`-- boltz/
```

Expected examples:

```text
model_store/rfdiffusion/Complex_base_ckpt.pt
model_store/proteinmpnn/soluble_model_weights/v_48_020.pt
model_store/colabfold/params/
model_store/colabfold/databases/
```

The pipeline does not download models automatically during a real run. Put
official files in `model_store/`, or configure the upstream tools to point at
equivalent paths.

The tested local setup used these source/model locations:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey

# RFdiffusion source, install, and official complex checkpoint.
git clone https://github.com/RosettaCommons/RFdiffusion.git external/RFdiffusion
conda run -n nowhey-rfdiffusion python -m pip install -r external/RFdiffusion/env/SE3Transformer/requirements.txt
conda run -n nowhey-rfdiffusion python -m pip install -e external/RFdiffusion/env/SE3Transformer
conda run -n nowhey-rfdiffusion python -m pip install -e external/RFdiffusion --no-deps
wget -O model_store/rfdiffusion/Complex_base_ckpt.pt \
  http://files.ipd.uw.edu/pub/RFdiffusion/e29311f6f1bf1af907f9ef9f44b8328b/Complex_base_ckpt.pt

# ProteinMPNN source and soluble model weights.
git clone https://github.com/dauparas/ProteinMPNN.git external/ProteinMPNN
mkdir -p model_store/proteinmpnn
cp -a external/ProteinMPNN/soluble_model_weights model_store/proteinmpnn/

# IPSAE source and bundled AF2 example.
git clone https://github.com/DunbrackLab/IPSAE.git external/IPSAE
gzip -dk external/IPSAE/Example/RAF1_KSR1_MEK1_9f755_scores_alphafold2_multimer_v3_model_1_seed_000.json.gz
```

Download ColabFold parameters into `model_store/colabfold/params`:

```bash
mkdir -p model_store/colabfold/params
conda run -n nowhey-colabfold colabfold_batch \
  --msa-mode single_sequence \
  --model-type alphafold2_ptm \
  --num-models 1 \
  --num-recycle 1 \
  --num-relax 0 \
  --data model_store/colabfold/params \
  path/to/tiny_probe.fasta \
  results/status/colabfold_model_probe/out
```

That command is only a small model-load probe; production ColabFold scoring
should use the real stage launchers. Boltz is optional for this pipeline; the
local preflight validates its import, CLI, and CUDA-enabled PyTorch, but does
not run a full Boltz prediction. In sandboxed runs, Boltz's CLI needs a writable
Numba cache path:

```bash
export NUMBA_CACHE_DIR="$PWD/work/numba_cache_boltz"
```

## Storage And VRAM Guide

Observed local model/source storage:

| Asset | Local path | Observed size | Git policy |
| --- | --- | ---: | --- |
| RFdiffusion checkpoint | `model_store/rfdiffusion/Complex_base_ckpt.pt` | 462 MB | ignored |
| ProteinMPNN soluble weights | `model_store/proteinmpnn/soluble_model_weights/` | 26 MB | ignored |
| ColabFold AF2 params | `model_store/colabfold/params/` | 3.5 GB | ignored |
| RFdiffusion source checkout | `external/RFdiffusion/` | 30 MB | ignored |
| ProteinMPNN source checkout | `external/ProteinMPNN/` | 216 MB | ignored |
| IPSAE source checkout | `external/IPSAE/` | 41 MB | ignored |

Practical hardware expectations for the FGFR2 mini-binder workflow:

| Stage | CPU/GPU need | Practical VRAM guidance |
| --- | --- | --- |
| receptor preparation, alignment, hotspot discovery | CPU | no GPU required |
| RFdiffusion backbones | CUDA GPU | 8-16 GB for small binder batches; 24 GB safer for larger batches |
| ProteinMPNN sequences | CPU or CUDA GPU | 2-4 GB if using GPU; CPU is usually acceptable |
| ColabFold/AF2-Multimer FGFR2 and FGFR1 scoring | CUDA GPU strongly preferred | 12-16 GB for small complexes; 24 GB safer with multiple models/recycles |
| ipSAE/contact parsing/ranking/reporting | CPU | no GPU required |
| optional Boltz cross-check | CUDA GPU preferred | 16-24 GB depending on input size and model/recycle settings |

Leave additional disk headroom for ColabFold outputs, generated PDB/CIF files,
logs, and ranked packets. A comfortable local working budget is at least
`10-20 GB` beyond the model storage above.

## Runtime Estimates

No real full-model NoWhey production run has been launched in this checkout
yet. The following ranges are planning estimates for a sequential local run on
a `24 GB` CUDA GPU, not measured guarantees. Runtime varies strongly with GPU
model, receptor crop size, binder length, MSA/template settings, ColabFold
model/recycle counts, and how much FGFR1 counter-screening is requested.

| RFdiffusion backbones | MPNN seq/backbone | Raw sequences | Suggested FGFR2 ColabFold budget | Suggested FGFR1 budget | Likely wall time on 24 GB sequential |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 4 | 400 | 150 | 50 | 6-12h |
| 200 | 4 | 800 | 250 | 75-100 | 9-18h |
| 300 | 4 | 1200 | 300 | 100 | 12-24h |
| 400 | 4 | 1600 | 350 | 125 | 16-30h |
| 500 | 4 | 2000 | 400 | 150 | 20-36h |
| 1000 | 4 | 4000 | 600 | 200 | 36-72h |
| 2000 | 4 | 8000 | 800 | 250 | 72-140h |
| 3000 | 4 | 12000 | 1000 | 300 | 100-200h |

For a 12-hour sprint, use 100 backbones if setup is still being proven, 200 if
the stack is ready, and 300 only on a known-fast workstation.

## Run The Pipeline

Dry-run command construction and stage contracts without model execution:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash run_nowhey_conda_pipeline.sh --clean-results --dry-run --skip-conda
```

Smoke test the full data flow with deterministic mock model outputs:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash run_nowhey_conda_pipeline.sh \
  --clean-results \
  --smoke \
  --skip-conda \
  --num-backbones 1 \
  --mpnn-seqs-per-backbone 2 \
  --fgfr2-score-budget 2 \
  --fgfr1-score-budget 2 \
  --top-n 2
```

Real run, after environments, external repositories, and model files are ready:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash run_nowhey_conda_pipeline.sh \
  --clean-results \
  --mode sprint \
  --num-backbones 200 \
  --mpnn-seqs-per-backbone 4 \
  --fgfr2-score-budget 250 \
  --fgfr1-score-budget 100 \
  --top-n 50
```

## Stage Outputs

Important files:

```text
results/prepared/
results/hotspot_discovery/recommended_hotspots.json
results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh
results/mpnn_sequences/all_mpnn_sequences.fasta
results/prefilter/candidates_for_fgfr2_colabfold.csv
results/colabfold_fgfr2/
results/colabfold_fgfr1/
results/metrics/fgfr2_interface_metrics_with_ipsae.csv
results/metrics/fgfr1_interface_metrics_with_ipsae.csv
results/ranked/all_designs_scored.csv
results/ranked/top_50.csv
results/wetlab_packet/top_50_for_submission.fasta
results/wetlab_packet/final_report.md
```

## Tests

Run lightweight tests that do not download models:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash tests/dry_run_nowhey_conda_pipeline.sh
bash tests/smoke_nowhey_conda_pipeline.sh
```

The dry run validates command construction and stage contracts. The smoke run
creates synthetic model outputs so the full pipeline can produce ranked rows and
a final packet without RFdiffusion, ProteinMPNN, ColabFold, or IPSAE weights.

After the real conda environments, upstream repositories, and model files are
installed, run the isolated model-load preflight:

```bash
bash tests/check_model_env_loads.sh
```

This test runs each task-specific conda environment sequentially. It checks
imports, CUDA visibility where relevant, source files, RFdiffusion and
ProteinMPNN checkpoint loading, the ColabFold tiny probe output, IPSAE's bundled
AF2 example, and optional Boltz import/CLI/CUDA readiness. It does not download
or install anything. The latest local run completed with `13 passed, 0 failed`;
the log is written to `results/status/model_env_load_checks.log`.

## Important Scientific Guardrails

- Smoke outputs are fake plumbing artifacts, not real designs.
- Fallback ipSAE-like scores are heuristic and clearly labeled as fallback.
- Real final ranking should use real ColabFold/AlphaFold-Multimer outputs,
  real contact metrics, and official ipSAE where available.
- No computational score proves binding, selectivity, KD, IC50, or pathway
  modulation. Wet-lab validation against FGFR2 and FGFR1 remains mandatory.

## Upstream Tools

The environment and launcher structure follows the roles documented by the
upstream projects:

- RFdiffusion: hotspot-guided backbone generation
  (`https://github.com/RosettaCommons/RFdiffusion`).
- ProteinMPNN: sequence design from fixed/generated backbones
  (`https://github.com/dauparas/ProteinMPNN`).
- ColabFold/AlphaFold-Multimer: complex prediction and confidence scoring
  (`https://github.com/YoshitakaMo/localcolabfold`).
- IPSAE: interface-confidence scoring from predicted complexes
  (`https://github.com/DunbrackLab/IPSAE`).
- Boltz: optional structure/affinity cross-check
  (`https://github.com/jwohlwend/boltz`).
