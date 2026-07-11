#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

MODE="${MODE:-sprint}"
NUM_BACKBONES="${NUM_BACKBONES:-200}"
COMMAND_ARGS=()
RUN_ARGS=()
[[ "${NOWHEY_DRY_RUN:-0}" == "1" ]] && COMMAND_ARGS+=(--dry-run) && RUN_ARGS+=(--dry-run)
[[ "${NOWHEY_SMOKE:-0}" == "1" ]] && RUN_ARGS+=(--mock)

activate_nowhey_env nowhey-rfdiffusion
ensure_model_store
cd "${NOWHEY_ROOT}"

export RFDIFFUSION_PYTHON="${RFDIFFUSION_PYTHON:-$(python_bin)}"
"$(python_bin)" scripts/06_make_rfdiffusion_commands.py \
  --root "${NOWHEY_ROOT}" \
  --mode "${MODE}" \
  --num-backbones "${NUM_BACKBONES}" \
  "${COMMAND_ARGS[@]}"
"$(python_bin)" scripts/07_run_rfdiffusion_stage.py \
  --root "${NOWHEY_ROOT}" \
  "${RUN_ARGS[@]}"
