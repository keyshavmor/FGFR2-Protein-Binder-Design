# NoWhey nohup Pipeline Commands

Use this from the nowhey root:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/nowhey
mkdir -p logs/nohup
```

## Top-Level Launcher

This runs the original top pipeline script in the background and writes a
stable nohup log:

```bash
nohup bash run_nowhey_pipeline.sh \
  --receptors /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  --mode sprint \
  --num-backbones 200 \
  --mpnn-seqs-per-backbone 4 \
  --fgfr2-score-budget 250 \
  --fgfr1-score-budget 100 \
  --clean-results \
  > logs/nohup/run_nowhey_pipeline.nohup.log 2>&1 &
```

Monitor it with:

```bash
tail -f logs/nohup/run_nowhey_pipeline.nohup.log
tail -f logs/pipeline_progress_latest.log
```

Stage stdout/stderr from the top script is also written to
`logs/stages/<stage>.log`. The top progress log prints the exact stage log path
for each stage and includes the last lines when a stage fails.

## Stage-Managed Whole Pipeline

This runs the stricter stage-managed launcher. Each stage activates its own UV
environment, runs package preflight, writes status files, and skips completed
non-dry-run stages unless `--force` is supplied.

```bash
nohup bash stage_pipelines/run_all_stages.sh \
  --receptors /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  --mode sprint \
  --num-backbones 200 \
  --mpnn-seqs-per-backbone 4 \
  --fgfr2-score-budget 250 \
  --fgfr1-score-budget 100 \
  > logs/nohup/run_all_stages.nohup.log 2>&1 &
```

Monitor it with:

```bash
tail -f logs/nohup/run_all_stages.nohup.log
tail -f logs/stage_pipeline_progress_latest.log
```

## Stage-Wise nohup Commands

Run these in order when you want manual control. Add `--force` to rerun a stage
whose `results/status/<stage>.done.json` marker already exists. Add `--dry-run`
for lightweight command/output validation.

### 00 Setup

```bash
nohup bash stage_pipelines/00_setup.sh \
  > logs/nohup/00_setup.nohup.log 2>&1 &
tail -f logs/nohup/00_setup.nohup.log
```

Outputs and status:

- `results/setup/`
- `results/status/00_setup.done.json`

### 01 Prepare Hotspots

```bash
nohup bash stage_pipelines/01_prepare_hotspots.sh \
  --receptors /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  > logs/nohup/01_prepare_hotspots.nohup.log 2>&1 &
tail -f logs/nohup/01_prepare_hotspots.nohup.log
```

Outputs and status:

- `results/prepared/`
- `results/hotspot_discovery/`
- `results/status/01_prepare_hotspots.done.json`

### 02 RFdiffusion

First verify that RFdiffusion sees CUDA through both PyTorch and DGL:

```bash
bash stage_pipelines/02_rfdiffusion.sh --preflight-only
cat results/status/02_rfdiffusion_preflight.json
```

If this fails with `DGL is installed, but this build does not support CUDA`,
the RFdiffusion environment has CPU-only DGL. Install a CUDA-enabled DGL build
inside `envs/rfdiffusion/.venv` before launching the stage. The symptom in the
stage log is usually:

```text
DGLError: Operator Range does not support cuda device
```

```bash
nohup bash stage_pipelines/02_rfdiffusion.sh \
  --mode sprint \
  --num-backbones 200 \
  > logs/nohup/02_rfdiffusion.nohup.log 2>&1 &
tail -f logs/nohup/02_rfdiffusion.nohup.log
```

Outputs and status:

- `results/rfdiffusion_backbones/`
- `results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh`
- `results/status/02_rfdiffusion.done.json`

### 03 ProteinMPNN and Sequence Prefilter

```bash
nohup bash stage_pipelines/03_proteinmpnn.sh \
  --mode sprint \
  --mpnn-seqs-per-backbone 4 \
  --fgfr2-score-budget 250 \
  > logs/nohup/03_proteinmpnn.nohup.log 2>&1 &
tail -f logs/nohup/03_proteinmpnn.nohup.log
```

Outputs and status:

- `results/mpnn_sequences/`
- `results/prefilter/`
- `results/status/03_proteinmpnn.done.json`

### 04 ColabFold FGFR2

```bash
nohup bash stage_pipelines/04_colabfold_fgfr2.sh \
  > logs/nohup/04_colabfold_fgfr2.nohup.log 2>&1 &
tail -f logs/nohup/04_colabfold_fgfr2.nohup.log
```

Outputs and status:

- `results/colabfold_fgfr2/`
- `results/metrics/fgfr2_colabfold_parse.csv`
- `results/status/04_colabfold_fgfr2.done.json`

### 05 Metrics and FGFR1 Counter-Screen

```bash
nohup bash stage_pipelines/05_metrics_fgfr1.sh \
  --fgfr1-score-budget 100 \
  > logs/nohup/05_metrics_fgfr1.nohup.log 2>&1 &
tail -f logs/nohup/05_metrics_fgfr1.nohup.log
```

Outputs and status:

- `results/metrics/fgfr2_interface_metrics_with_ipsae.csv`
- `results/colabfold_fgfr1/`
- `results/metrics/fgfr1_interface_metrics_with_ipsae.csv`
- `results/metrics/rejected_fgfr1_offtargets.csv`
- `results/status/05_metrics_fgfr1.done.json`

### 06 Rank and Export

```bash
nohup bash stage_pipelines/06_rank_export.sh \
  --command "stage-wise nohup run" \
  > logs/nohup/06_rank_export.nohup.log 2>&1 &
tail -f logs/nohup/06_rank_export.nohup.log
```

Outputs and status:

- `results/ranked/all_designs_scored.csv`
- `results/ranked/top_50.csv`
- `results/wetlab_packet/top_50_for_submission.fasta`
- `results/wetlab_packet/pymol/view_all_top50.pml`
- `results/wetlab_packet/fastas/rank_*.fasta`
- `results/status/06_rank_export.done.json`

## Quick Preflight and Dry Run

Before a real run, use:

```bash
nohup bash stage_pipelines/run_all_stages.sh \
  --receptors /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  --mode sprint \
  --num-backbones 2 \
  --mpnn-seqs-per-backbone 1 \
  --fgfr2-score-budget 2 \
  --fgfr1-score-budget 1 \
  --dry-run \
  --clean-results \
  > logs/nohup/run_all_stages_dry_run.nohup.log 2>&1 &
tail -f logs/nohup/run_all_stages_dry_run.nohup.log
```

For environment-only checks:

```bash
bash stage_pipelines/run_all_stages.sh --preflight-only
```
