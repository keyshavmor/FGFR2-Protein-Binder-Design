#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

bash run_nowhey_conda_pipeline.sh \
  --clean-results \
  --dry-run \
  --skip-conda \
  --num-backbones 2 \
  --mpnn-seqs-per-backbone 1 \
  --fgfr2-score-budget 2 \
  --fgfr1-score-budget 1 \
  --top-n 2

test -f results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb
test -f results/hotspot_discovery/recommended_hotspots.json
test -f results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh
test -f results/rfdiffusion_backbones/RFDIFFUSION_NOT_RUN.md
test -f results/wetlab_packet/final_report.md

echo "dry_run_nowhey_conda_pipeline.sh passed"
