# FGFR2 Protein Binder Design

This repository captures the Future of Health Hackathon 2026 FGFR2 protein
binder design work. The challenge is to generate short candidate binders for
FGFR2, using structure-aware computational design while keeping an eye on
FGFR1 off-target risk.

There are two complementary pipelines:

| Pipeline | Folder | Philosophy | Current maturity |
| --- | --- | --- | --- |
| BoltzGen | `BoltzGen-FGFR2/` | End-to-end generative BoltzGen workflow: generate, fold, filter, rank. | Result-complete: real smoke, 50-design, and 500-design runs are present. |
| NoWhey | `NoWhey-FGFR2-Selective-Binder-Design/nowhey/` | Modular selectivity funnel: FGFR2/FGFR1 prep, hotspot discovery, RFdiffusion, ProteinMPNN, ColabFold, ipSAE/contact metrics, FGFR1 counter-screen. | Technically ready: environments and model-load checks pass; real full-model run still needs to be launched. |

## Direct Answer

BoltzGen and NoWhey now compare well as organized, documented, runnable
pipelines, but they are not at the same competitive-result stage yet.

BoltzGen is currently the competitive result baseline because it has completed
real runs and ranked design outputs. NoWhey is now correctly set up to work:
the conda environments exist under `~/anaconda3/envs`, model/checkpoint loading
passes, source checkouts are wired correctly, and the renamed launcher dry-run
completes. NoWhey becomes equally competitive only after a real RFdiffusion ->
ProteinMPNN -> ColabFold -> ipSAE/FGFR1 counter-screen run produces real ranked
candidates.

## Challenge, Purpose, And Result Story

![Purpose](slides/Purpose.png)

![Target receptor](slides/Target_Receptor.png)

![Approach](slides/Approach.png)

![Pipeline](slides/Pipeline.png)

![Selection criteria](slides/Selection_Criteria.png)

![Summary results](slides/Summary_Results.png)

![Top 5 candidates](slides/top5_candidates.png)

![Best result](slides/best_result.png)

![Rotating protein](slides/rotating_protein.gif)

## Pipeline Approaches

### BoltzGen

BoltzGen is the fastest route to completed candidate structures in this
repository. It uses one integrated design workflow driven by `design.yaml` and
local BoltzGen checkpoints:

```text
1DJS.cif + design.yaml
  -> boltzgen check
  -> boltzgen run --protocol protein-anything
  -> inverse folding / folding / filtering
  -> final_ranked_designs/
```

Best use case: produce a ranked candidate set quickly with the upstream
BoltzGen design machinery.

### NoWhey

NoWhey is more modular and more explicitly selectivity-aware. It starts from
the same FGFR2/FGFR1 receptor context, finds FGFR2-biased hotspot regions, then
passes candidates through generation, sequence design, positive FGFR2 scoring,
negative FGFR1 screening, and final ranking:

```text
1DJS.pdb + 1EVT.pdb
  -> receptor preparation and FGFR2/FGFR1 alignment
  -> selective hotspot discovery
  -> RFdiffusion backbone generation
  -> ProteinMPNN sequence design
  -> ColabFold/AF2-Multimer FGFR2 scoring
  -> ColabFold/AF2-Multimer FGFR1 counter-screen
  -> ipSAE/contact metrics
  -> ranked wet-lab packet
```

Best use case: a more conservative selectivity funnel where FGFR1 off-target
risk is scored explicitly before choosing final candidates.

## Results Summary

| Track | Run | Input scale | Final selected | Result type | Primary table |
| --- | --- | ---: | ---: | --- | --- |
| BoltzGen | smoke | 10 designs | 2 | real completed run | `BoltzGen-FGFR2/smoke_run/run/final_ranked_designs/final_designs_metrics_2.csv` |
| BoltzGen | run50 | 50 designs | 5 | real completed run | `BoltzGen-FGFR2/run50/run/final_ranked_designs/final_designs_metrics_5.csv` |
| BoltzGen | run500 | 500 designs | 20 | real completed run | `BoltzGen-FGFR2/run500/run/final_ranked_designs/final_designs_metrics_20.csv` |
| NoWhey | current checkout | 2 mock/smoke rows | 2 smoke-ranked rows | dry/smoke artifacts, not real designs | `NoWhey-FGFR2-Selective-Binder-Design/nowhey/results/ranked/top_50.csv` |

Top 5 candidates from the completed BoltzGen `run500` final table:

| Rank | design_id | design_to_target_iptm | min_design_to_target_pae | design_ptm | quality_score |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | design_302 | 0.64289 | 3.20298 | 0.84502 | 1.00000 |
| 2 | design_271 | 0.71772 | 3.02546 | 0.82535 | 0.99799 |
| 3 | design_222 | 0.63514 | 4.26543 | 0.86001 | 0.99599 |
| 4 | design_009 | 0.63092 | 3.72770 | 0.83336 | 0.99399 |
| 5 | design_125 | 0.66216 | 3.54006 | 0.82825 | 0.99198 |

NoWhey's latest model/environment preflight completed with:

```text
13 passed, 0 failed
```

Log:

```text
NoWhey-FGFR2-Selective-Binder-Design/nowhey/results/status/model_env_load_checks.log
```

## Environment Setup

### BoltzGen Environment

BoltzGen uses one conda environment:

```text
BoltzGen-FGFR2/envs/boltzgen.yml
/home/mandalorian/anaconda3/envs/boltzgen
```

Create or recreate it:

```bash
cd BoltzGen-FGFR2
conda env create -f envs/boltzgen.yml
```

If the YAML `prefix:` does not match your machine, create the environment at an
explicit path and pass it to the scripts:

```bash
conda env create --prefix /path/to/boltzgen -f envs/boltzgen.yml
CONDA_ENV_PREFIX=/path/to/boltzgen bash scripts/smoke_submit.sh
```

### NoWhey Environments

NoWhey uses one conda environment per block:

| Block | YAML | Environment |
| --- | --- | --- |
| receptor prep / hotspot discovery | `conda_envs/nowhey-orchestrator.yml` | `nowhey-orchestrator` |
| RFdiffusion | `conda_envs/nowhey-rfdiffusion.yml` | `nowhey-rfdiffusion` |
| ProteinMPNN | `conda_envs/nowhey-proteinmpnn.yml` | `nowhey-proteinmpnn` |
| ColabFold | `conda_envs/nowhey-colabfold.yml` | `nowhey-colabfold` |
| ipSAE | `conda_envs/nowhey-ipsae.yml` | `nowhey-ipsae` |
| reports/ranking | `conda_envs/nowhey-reports.yml` | `nowhey-reports` |
| optional Boltz | `conda_envs/nowhey-boltz.yml` | `nowhey-boltz` |

Create them:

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

## Model And Checkpoint Locations

| Pipeline | Asset | Local path | Observed size |
| --- | --- | --- | ---: |
| BoltzGen | model checkpoints | `BoltzGen-FGFR2/checkpoints/boltzgen-1/` | 7.5 GB total |
| BoltzGen | design checkpoint | `boltzgen1_diverse.ckpt` | 1.9 GB |
| BoltzGen | adherence checkpoint | `boltzgen1_adherence.ckpt` | 1.9 GB |
| BoltzGen | inverse-fold checkpoint | `boltzgen1_ifold.ckpt` | 13 MB |
| BoltzGen | Boltz folding checkpoint | `boltz2_conf_final.ckpt` | 2.1 GB |
| BoltzGen | Boltz affinity checkpoint | `boltz2_aff.ckpt` | 2.1 GB |
| NoWhey | RFdiffusion checkpoint | `nowhey/model_store/rfdiffusion/Complex_base_ckpt.pt` | 462 MB |
| NoWhey | ProteinMPNN soluble weights | `nowhey/model_store/proteinmpnn/soluble_model_weights/` | 26 MB |
| NoWhey | ColabFold params | `nowhey/model_store/colabfold/params/` | 3.5 GB |
| NoWhey | upstream sources | `nowhey/external/` | 286 MB |

Model weights, checkpoints, external source clones, caches, logs, and local
environment folders are ignored by `.gitignore`. Result folders are not ignored.

## Runtime And VRAM Expectations

The runtime numbers are mixed: BoltzGen has measured local runs in this
checkout, while NoWhey currently has model-load and dry/smoke validation but no
full real production run yet.

BoltzGen was run successfully on a local `NVIDIA GeForce RTX 3090` with
`24 GB` VRAM. The logs record the GPU and wall time, but they do not record
peak VRAM usage, so `24 GB` should be treated as the known-good tested target
rather than a measured minimum.

| Pipeline | Profile | Status | GPU/VRAM evidence | Wall time |
| --- | --- | --- | --- | ---: |
| BoltzGen | 10 designs, budget 2 | measured real run | RTX 3090, 24 GB known-good | 9m30s |
| BoltzGen | 50 designs, budget 5 | real results present, timing log not retained | likely same 24 GB target | not measured here |
| BoltzGen | 500 designs, budget 20 | measured real run | RTX 3090, 24 GB known-good | 4h41m |
| NoWhey | 100 RFdiffusion backbones, 4 MPNN seq/backbone, 150 FGFR2 and 50 FGFR1 ColabFold budget | estimate only | 24 GB recommended for sequential local run | 6-12h |
| NoWhey | 200 RFdiffusion backbones, 4 MPNN seq/backbone, 250 FGFR2 and 75-100 FGFR1 ColabFold budget | estimate only | 24 GB recommended for sequential local run | 9-18h |
| NoWhey | 500 RFdiffusion backbones, 4 MPNN seq/backbone, 400 FGFR2 and 150 FGFR1 ColabFold budget | estimate only | 24 GB recommended for sequential local run | 20-36h |

NoWhey stage-level VRAM guidance:

| Stage | Practical VRAM guidance |
| --- | --- |
| receptor preparation, alignment, hotspots, ranking | CPU only |
| RFdiffusion | 8-16 GB for small batches; 24 GB safer |
| ProteinMPNN | CPU acceptable; 2-4 GB if using GPU |
| ColabFold/AF2-Multimer | 12-16 GB for small complexes; 24 GB safer |
| optional Boltz cross-check | 16-24 GB depending on input size/settings |

## How To Run

### BoltzGen

Dry-run setup validation:

```bash
cd BoltzGen-FGFR2
DRY_RUN=1 OUTDIR="$PWD/check_out/dry_runs/smoke" bash scripts/smoke_submit.sh
```

Real local CUDA profiles:

```bash
cd BoltzGen-FGFR2
bash scripts/smoke_submit.sh
bash scripts/run50_submit.sh
bash scripts/run500_submit.sh
```

### NoWhey

Dry-run command construction:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash run_nowhey_conda_pipeline.sh --dry-run --skip-conda
```

Check environments and model loading:

```bash
cd NoWhey-FGFR2-Selective-Binder-Design/nowhey
bash tests/check_model_env_loads.sh
```

Real run after models and external repos are installed:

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

## Scientific Guardrail

All rankings here are computational prioritization outputs. They are not
measured binding affinity, selectivity, KD, IC50, pathway modulation, or safety
claims. Wet-lab validation against FGFR2 and FGFR1 remains mandatory.
