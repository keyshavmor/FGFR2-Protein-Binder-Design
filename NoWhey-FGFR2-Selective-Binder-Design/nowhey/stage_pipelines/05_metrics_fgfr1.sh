#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="05_metrics_fgfr1"
STAGE_ARGS=()
FGFR1_SCORE_BUDGET="100"
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
while [[ ${#STAGE_ARGS[@]} -gt 0 ]]; do
  case "${STAGE_ARGS[0]}" in
    --fgfr1-score-budget) FGFR1_SCORE_BUDGET="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    *) echo "Unknown arg: ${STAGE_ARGS[0]}" >&2; exit 2 ;;
  esac
done
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env ipsae
preflight_packages "$STAGE_NAME" "json,csv,pathlib"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
DRY_ARGS=()
[[ "$DRY_RUN" == "true" ]] && DRY_ARGS+=(--dry-run)
run_python_stage scripts/14_compute_interface_metrics.py --screen fgfr2
run_python_stage scripts/15_compute_ipsae_wrapper.py --screen fgfr2
run_python_stage scripts/16_fgfr1_counter_screen.py --fgfr1-score-budget "$FGFR1_SCORE_BUDGET" --prepare-only
run_python_stage scripts/12_run_colabfold_stage.py --screen fgfr1 "${DRY_ARGS[@]}"
run_python_stage scripts/13_parse_colabfold_outputs.py --screen fgfr1
run_python_stage scripts/14_compute_interface_metrics.py --screen fgfr1
run_python_stage scripts/15_compute_ipsae_wrapper.py --screen fgfr1
run_python_stage scripts/16_fgfr1_counter_screen.py --fgfr1-score-budget "$FGFR1_SCORE_BUDGET"
mark_stage_done "$STAGE_NAME"
deactivate_current_env

