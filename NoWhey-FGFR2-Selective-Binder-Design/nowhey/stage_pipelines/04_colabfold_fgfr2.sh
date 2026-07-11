#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="04_colabfold_fgfr2"
STAGE_ARGS=()
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env colabfold
preflight_packages "$STAGE_NAME" "json,csv,pathlib"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
DRY_ARGS=()
[[ "$DRY_RUN" == "true" ]] && DRY_ARGS+=(--dry-run)
run_python_stage scripts/11_make_colabfold_fastas.py
run_python_stage scripts/12_run_colabfold_stage.py --screen fgfr2 "${DRY_ARGS[@]}"
run_python_stage scripts/13_parse_colabfold_outputs.py --screen fgfr2
mark_stage_done "$STAGE_NAME"
deactivate_current_env

