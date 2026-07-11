#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

bash run_nowhey_conda_pipeline.sh \
  --clean-results \
  --smoke \
  --skip-conda \
  --num-backbones 1 \
  --mpnn-seqs-per-backbone 2 \
  --fgfr2-score-budget 2 \
  --fgfr1-score-budget 2 \
  --top-n 2

test -s results/rfdiffusion_backbones/fgfr2_hotspot_mock_000.pdb
test -s results/mpnn_sequences/all_mpnn_sequences.fasta
test -s results/prefilter/candidates_for_fgfr2_colabfold.csv
test -s results/metrics/fgfr2_interface_metrics_with_ipsae.csv
test -s results/metrics/fgfr1_interface_metrics_with_ipsae.csv
test -s results/ranked/top_50.csv
test -s results/wetlab_packet/top_50_for_submission.fasta
test -s results/wetlab_packet/final_report.md

python3 - <<'PY'
import csv
from pathlib import Path
rows = list(csv.DictReader(Path("results/ranked/top_50.csv").open()))
assert rows, "expected ranked smoke rows"
assert rows[0].get("sequence"), "top ranked row must contain a sequence"
assert rows[0].get("final_selectivity_score") not in ("", None), "missing score"
assert float(rows[0].get("fgfr2_total_interface_heavy_atom_contacts") or 0) > 0, "expected nonzero mock FGFR2 contacts"
assert rows[0].get("fgfr2_ipsae_fallback") not in ("", None), "expected fallback ipSAE smoke score"
print("ranked smoke rows:", len(rows))
PY

echo "smoke_nowhey_conda_pipeline.sh passed"
