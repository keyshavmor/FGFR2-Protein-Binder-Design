#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="00_setup"
STAGE_ARGS=()
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env orchestrator
preflight_packages "$STAGE_NAME" "json,csv,pathlib"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
run_python_stage scripts/00_analyze_codebase_deps.py
run_python_stage scripts/01_setup_external_tools.py
mark_stage_done "$STAGE_NAME"
deactivate_current_env

