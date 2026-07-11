#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RECEPTORS="/home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors"

cd "${ROOT}"

bash run_nowhey_pipeline.sh \
  --receptors "${RECEPTORS}" \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  --mode sprint \
  --num-backbones 2 \
  --mpnn-seqs-per-backbone 1 \
  --fgfr2-score-budget 2 \
  --fgfr1-score-budget 1 \
  --clean-results \
  --dry-run

required=(
  "results/prepared/receptor_preparation_report.md"
  "results/hotspot_discovery/recommended_hotspots.yaml"
  "results/hotspot_discovery/fgfr2_selective_residue_scores.csv"
  "results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh"
  "results/rfdiffusion_backbones/RFDIFFUSION_NOT_RUN.md"
  "results/mpnn_sequences/PROTEINMPNN_NOT_RUN.md"
  "results/colabfold_fgfr2/COLABFOLD_NOT_RUN.md"
  "results/wetlab_packet/final_report.md"
  "logs/pipeline_progress_latest.log"
  "logs/pipeline_events.jsonl"
  "logs/stages/20_make_final_report.log"
)

for path in "${required[@]}"; do
  [[ -s "${path}" ]] || {
    echo "Expected smoke-test artifact missing or empty: ${path}" >&2
    exit 1
  }
done

grep -q "Manual hotspots validated" results/prepared/receptor_preparation_report.md
grep -q "Expanded RFdiffusion hotspots" results/hotspot_discovery/hotspot_discovery_report.md
grep -q "Pipeline progress log" logs/pipeline_progress_latest.log
grep -q "Pipeline finished" logs/pipeline_progress_latest.log
grep -q "Pipeline completed" logs/stages/20_make_final_report.log

echo "smoke_dry_run_pipeline passed"
