#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="06_rank_export"
STAGE_ARGS=()
COMMAND_USED=""
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
while [[ ${#STAGE_ARGS[@]} -gt 0 ]]; do
  case "${STAGE_ARGS[0]}" in
    --command) COMMAND_USED="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    *) echo "Unknown arg: ${STAGE_ARGS[0]}" >&2; exit 2 ;;
  esac
done
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env reports
preflight_packages "$STAGE_NAME" "json,csv,pathlib"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
run_python_stage scripts/17_rank_designs.py
run_python_stage scripts/18_optional_boltz_crosscheck.py
run_python_stage scripts/19_make_top50_packet.py --top-n 50
run_python_stage scripts/20_make_final_report.py --command "$COMMAND_USED"
mark_stage_done "$STAGE_NAME"
deactivate_current_env

