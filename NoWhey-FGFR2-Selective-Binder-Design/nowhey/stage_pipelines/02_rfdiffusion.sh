#!/usr/bin/env bash
set -euo pipefail
STAGE_NAME="02_rfdiffusion"
STAGE_ARGS=()
MODE="sprint"
NUM_BACKBONES="200"
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/stage_common.sh"
parse_common_stage_args "$@"
while [[ ${#STAGE_ARGS[@]} -gt 0 ]]; do
  case "${STAGE_ARGS[0]}" in
    --mode) MODE="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    --num-backbones) NUM_BACKBONES="${STAGE_ARGS[1]}"; STAGE_ARGS=("${STAGE_ARGS[@]:2}") ;;
    *) echo "Unknown arg: ${STAGE_ARGS[0]}" >&2; exit 2 ;;
  esac
done
if stage_is_done "$STAGE_NAME"; then stage_log "resume skip"; exit 0; fi
activate_stage_env rfdiffusion
export PYTHONPATH="${NOWHEY_ROOT}/external/RFdiffusion:${NOWHEY_ROOT}/external/RFdiffusion/env/SE3Transformer:${PYTHONPATH:-}"
export DGLBACKEND=pytorch
export RFDIFFUSION_PYTHON="$(stage_python)"
preflight_packages "$STAGE_NAME" "torch,hydra,omegaconf,dgl,e3nn,pyrsistent,rfdiffusion,se3_transformer"
[[ "$PREFLIGHT_ONLY" == "true" ]] && exit 0
DRY_ARGS=()
[[ "$DRY_RUN" == "true" ]] && DRY_ARGS+=(--dry-run)
run_python_stage scripts/06_make_rfdiffusion_commands.py --mode "$MODE" --num-backbones "$NUM_BACKBONES" "${DRY_ARGS[@]}"
run_python_stage scripts/07_run_rfdiffusion_stage.py "${DRY_ARGS[@]}"
mark_stage_done "$STAGE_NAME"
deactivate_current_env

