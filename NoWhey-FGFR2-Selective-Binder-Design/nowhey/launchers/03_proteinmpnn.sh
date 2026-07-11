#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

MPNN_SEQS_PER_BACKBONE="${MPNN_SEQS_PER_BACKBONE:-4}"
FGFR2_SCORE_BUDGET="${FGFR2_SCORE_BUDGET:-250}"
MODE="${MODE:-sprint}"
EXTRA_ARGS=()
[[ "${NOWHEY_DRY_RUN:-0}" == "1" ]] && EXTRA_ARGS+=(--dry-run)
[[ "${NOWHEY_SMOKE:-0}" == "1" ]] && EXTRA_ARGS+=(--mock)

activate_nowhey_env nowhey-proteinmpnn
ensure_model_store
cd "${NOWHEY_ROOT}"

export PROTEINMPNN_PYTHON="${PROTEINMPNN_PYTHON:-$(python_bin)}"
"$(python_bin)" scripts/08_run_proteinmpnn_stage.py \
  --root "${NOWHEY_ROOT}" \
  --num-seq-per-backbone "${MPNN_SEQS_PER_BACKBONE}" \
  "${EXTRA_ARGS[@]}"
"$(python_bin)" scripts/10_prefilter_backbones_and_sequences.py \
  --root "${NOWHEY_ROOT}" \
  --mode "${MODE}" \
  --fgfr2-score-budget "${FGFR2_SCORE_BUDGET}"
