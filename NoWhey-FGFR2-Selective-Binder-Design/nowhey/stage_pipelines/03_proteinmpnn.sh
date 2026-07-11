#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="03_proteinmpnn"
STAGE_ARGS=()
MPNN_SEQS_PER_BACKBONE="4"
FGFR2_SCORE_BUDGET="250"
MODE="sprint"
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
while [[ ${#STAGE_ARGS[@]} -gt 0 ]]; do
  case "${STAGE_ARGS[0]}" in
    --mpnn-seqs-per-backbone) MPNN_SEQS_PER_BACKBONE="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    --fgfr2-score-budget) FGFR2_SCORE_BUDGET="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    --mode) MODE="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    *) echo "Unknown arg: ${STAGE_ARGS[0]}" >&2; exit 2 ;;
  esac
done
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env proteinmpnn
preflight_packages "$STAGE_NAME" "json,csv,pathlib"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
DRY_ARGS=()
[[ "$DRY_RUN" == "true" ]] && DRY_ARGS+=(--dry-run)
run_python_stage scripts/08_run_proteinmpnn_stage.py --num-seq-per-backbone "$MPNN_SEQS_PER_BACKBONE" "${DRY_ARGS[@]}"
run_python_stage scripts/09_optional_run_carbonara_stage.py
run_python_stage scripts/10_prefilter_backbones_and_sequences.py --mode "$MODE" --fgfr2-score-budget "$FGFR2_SCORE_BUDGET"
mark_stage_done "$STAGE_NAME"
deactivate_current_env

