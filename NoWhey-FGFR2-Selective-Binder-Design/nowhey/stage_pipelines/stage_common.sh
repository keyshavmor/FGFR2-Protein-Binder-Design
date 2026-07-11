#!/usr/bin/env bash
set -euo pipefail

NOWHEY_ROOT="${NOWHEY_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
FORCE_STAGE="${FORCE_STAGE:-false}"
DRY_RUN="${DRY_RUN:-false}"
PREFLIGHT_ONLY="${PREFLIGHT_ONLY:-false}"
USE_STAGE_ENV="${USE_STAGE_ENV:-true}"

stage_ts() {
  date -u +%Y-%m-%dT%H:%M:%SZ
}

stage_log() {
  echo "[$(stage_ts)] [$STAGE_NAME] $*"
}

mark_stage_done() {
  local stage="$1"
  mkdir -p "${NOWHEY_ROOT}/results/status"
  local suffix="done"
  if [[ "${DRY_RUN}" == "true" ]]; then
    suffix="dry_run_done"
  fi
  python3 - "$stage" "${DRY_RUN}" "${NOWHEY_ROOT}/results/status/${stage}.${suffix}.json" <<'PY'
import json, sys
from datetime import datetime, timezone
stage, dry_run, path = sys.argv[1], sys.argv[2], sys.argv[3]
with open(path, "w") as handle:
    json.dump({"stage": stage, "status": "done", "dry_run": dry_run == "true", "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}, handle, indent=2)
    handle.write("\n")
PY
}

stage_is_done() {
  local stage="$1"
  [[ -f "${NOWHEY_ROOT}/results/status/${stage}.done.json" && "${FORCE_STAGE}" != "true" ]]
}

deactivate_current_env() {
  if [[ -n "${VIRTUAL_ENV:-}" ]]; then
    deactivate || true
  fi
}

ensure_uv_env() {
  local env_name="$1"
  local env_dir="${NOWHEY_ROOT}/envs/${env_name}"
  if [[ "${USE_STAGE_ENV}" != "true" ]]; then
    return 0
  fi
  if [[ ! -x "${env_dir}/.venv/bin/python" ]]; then
    stage_log "creating env ${env_name}"
    (cd "${env_dir}" && uv venv .venv && uv sync)
  fi
}

activate_stage_env() {
  local env_name="$1"
  ensure_uv_env "$env_name"
  if [[ "${USE_STAGE_ENV}" == "true" ]]; then
    deactivate_current_env
    # shellcheck disable=SC1090
    source "${NOWHEY_ROOT}/envs/${env_name}/.venv/bin/activate"
    stage_log "activated env ${env_name}: ${VIRTUAL_ENV}"
  fi
}

stage_python() {
  if [[ "${USE_STAGE_ENV}" == "true" && -n "${VIRTUAL_ENV:-}" ]]; then
    echo "${VIRTUAL_ENV}/bin/python"
  elif command -v python >/dev/null 2>&1; then
    command -v python
  else
    command -v python3
  fi
}

preflight_packages() {
  local stage="$1"
  local packages="$2"
  local py
  py="$(stage_python)"
  "$py" "${NOWHEY_ROOT}/scripts/preflight_stage_env.py" --root "${NOWHEY_ROOT}" --stage "$stage" --packages "$packages"
}

run_python_stage() {
  local script="$1"
  shift
  local py
  py="$(stage_python)"
  "$py" "${NOWHEY_ROOT}/${script}" --root "${NOWHEY_ROOT}" "$@"
}

parse_common_stage_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --root) NOWHEY_ROOT="$(realpath "$2")"; shift 2 ;;
      --dry-run) DRY_RUN="true"; shift ;;
      --force) FORCE_STAGE="true"; shift ;;
      --preflight-only) PREFLIGHT_ONLY="true"; shift ;;
      --no-stage-env) USE_STAGE_ENV="false"; shift ;;
      *) STAGE_ARGS+=("$1"); shift ;;
    esac
  done
}
