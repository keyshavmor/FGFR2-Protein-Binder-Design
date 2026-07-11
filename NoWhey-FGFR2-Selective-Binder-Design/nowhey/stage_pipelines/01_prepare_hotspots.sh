#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="01_prepare_hotspots"
STAGE_ARGS=()
RECEPTORS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)/BoltzGen-FGFR2"
TARGET_PDB="1DJS.pdb"
OFFTARGET_PDB="1EVT.pdb"
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
while [[ ${#STAGE_ARGS[@]} -gt 0 ]]; do
  case "${STAGE_ARGS[0]}" in
    --receptors) RECEPTORS_DIR="$(realpath "${STAGE_ARGS[1]}")"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    --target-pdb) TARGET_PDB="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    --offtarget-pdb) OFFTARGET_PDB="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    *) echo "Unknown arg: ${STAGE_ARGS[0]}" >&2; exit 2 ;;
  esac
done
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env orchestrator
preflight_packages "$STAGE_NAME" "json,csv,pathlib"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
run_python_stage scripts/02_prepare_receptors.py --receptors-dir "$RECEPTORS_DIR" --fgfr2-pdb "$TARGET_PDB" --fgfr1-pdb "$OFFTARGET_PDB"
run_python_stage scripts/03_align_fgfr2_fgfr1.py
run_python_stage scripts/04_discover_selective_hotspots.py
run_python_stage scripts/05_make_pymol_hotspot_scripts.py
mark_stage_done "$STAGE_NAME"
deactivate_current_env
