#!/usr/bin/env bash
# Shared launcher helpers for the NoWhey conda pipeline.

set -euo pipefail

NOWHEY_ROOT="${NOWHEY_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
CONDA_ROOT="${CONDA_ROOT:-/home/mandalorian/anaconda3}"
CONDA_ENVS_ROOT="${CONDA_ENVS_ROOT:-${CONDA_ROOT}/envs}"
MODEL_STORE_ROOT="${MODEL_STORE_ROOT:-${NOWHEY_ROOT}/model_store}"

export NOWHEY_DRY_RUN="${NOWHEY_DRY_RUN:-0}"
export NOWHEY_SMOKE="${NOWHEY_SMOKE:-0}"
export NOWHEY_SKIP_CONDA="${NOWHEY_SKIP_CONDA:-0}"

activate_nowhey_env() {
  local env_name="$1"
  if [[ "${NOWHEY_SKIP_CONDA:-0}" == "1" ]]; then
    echo "[ENV] NOWHEY_SKIP_CONDA=1; using current Python for ${env_name}"
    return 0
  fi
  local env_prefix="${CONDA_ENVS_ROOT}/${env_name}"
  if [[ ! -f "${CONDA_ROOT}/etc/profile.d/conda.sh" ]]; then
    echo "ERROR: conda activation script not found at ${CONDA_ROOT}/etc/profile.d/conda.sh" >&2
    exit 1
  fi
  if [[ ! -d "${env_prefix}" ]]; then
    echo "ERROR: missing conda env ${env_prefix}" >&2
    echo "Create it with: conda env create -f conda_envs/${env_name}.yml" >&2
    exit 1
  fi
  # shellcheck source=/home/mandalorian/anaconda3/etc/profile.d/conda.sh
  source "${CONDA_ROOT}/etc/profile.d/conda.sh"
  conda activate "${env_prefix}"
  echo "[ENV] activated ${env_prefix}"
}

python_bin() {
  if command -v python >/dev/null 2>&1; then
    command -v python
  else
    command -v python3
  fi
}

ensure_model_store() {
  mkdir -p \
    "${MODEL_STORE_ROOT}/rfdiffusion" \
    "${MODEL_STORE_ROOT}/proteinmpnn" \
    "${MODEL_STORE_ROOT}/colabfold" \
    "${MODEL_STORE_ROOT}/ipsae" \
    "${MODEL_STORE_ROOT}/boltz"
}
