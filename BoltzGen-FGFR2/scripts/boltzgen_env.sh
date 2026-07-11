#!/usr/bin/env bash
# Shared BoltzGen conda environment setup and local CUDA runner helpers.
# Source this file from another bash script; do not execute it directly.

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  echo "This helper must be sourced, not executed." >&2
  exit 1
fi

: "${CONDA_ROOT:=/home/mandalorian/anaconda3}"
: "${CONDA_ENV_NAME:=boltzgen}"

if [[ -z "${CONDA_ENV_PREFIX:-}" ]]; then
  CONDA_ENV_PREFIX="${CONDA_ROOT}/envs/${CONDA_ENV_NAME}"
  # Accept the common typo/path variant mentioned in notes: anaconda3/env/boltzgen.
  if [[ ! -d "${CONDA_ENV_PREFIX}" && -d "${CONDA_ROOT}/env/${CONDA_ENV_NAME}" ]]; then
    CONDA_ENV_PREFIX="${CONDA_ROOT}/env/${CONDA_ENV_NAME}"
  fi
fi

if [[ ! -f "${CONDA_ROOT}/etc/profile.d/conda.sh" ]]; then
  echo "Cannot find conda activation script at ${CONDA_ROOT}/etc/profile.d/conda.sh" >&2
  return 1
fi

if [[ ! -d "${CONDA_ENV_PREFIX}" ]]; then
  echo "Cannot find BoltzGen conda environment at ${CONDA_ENV_PREFIX}" >&2
  echo "Set CONDA_ENV_PREFIX=/absolute/path/to/the/boltzgen/environment if it lives elsewhere." >&2
  return 1
fi

# shellcheck source=/home/mandalorian/anaconda3/etc/profile.d/conda.sh
source "${CONDA_ROOT}/etc/profile.d/conda.sh"
conda activate "${CONDA_ENV_PREFIX}"

export PYTHONNOUSERSITE="${PYTHONNOUSERSITE:-1}"
export MPLCONFIGDIR="${MPLCONFIGDIR:-${WORKDIR:-$(pwd)}/.cache/matplotlib}"
export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"
export HF_DATASETS_OFFLINE="${HF_DATASETS_OFFLINE:-1}"
mkdir -p "${MPLCONFIGDIR}"

if ! command -v boltzgen >/dev/null 2>&1; then
  echo "The active conda environment does not provide the 'boltzgen' command." >&2
  echo "Active CONDA_PREFIX: ${CONDA_PREFIX:-unset}" >&2
  return 1
fi

# Make bundled NVIDIA libraries and cuequivariance_ops loadable when installed as wheels.
site_packages=()
for candidate in "${CONDA_PREFIX}"/lib/python*/site-packages; do
  [[ -d "${candidate}" ]] && site_packages+=("${candidate}")
done

ld_entries=()
for sp in "${site_packages[@]}"; do
  [[ -d "${sp}/cuequivariance_ops/lib" ]] && ld_entries+=("${sp}/cuequivariance_ops/lib")
  if [[ -d "${sp}/nvidia" ]]; then
    while IFS= read -r -d '' libdir; do
      ld_entries+=("${libdir}")
    done < <(find "${sp}/nvidia" -mindepth 2 -type d -name lib -print0)
  fi
done

if ((${#ld_entries[@]})); then
  old_ifs="${IFS}"
  IFS=:
  new_ld_path="${ld_entries[*]}"
  IFS="${old_ifs}"
  export LD_LIBRARY_PATH="${new_ld_path}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
fi

boltzgen_print_diagnostics() {
  echo "Host: $(hostname)"
  echo "Workdir: ${WORKDIR:-$(pwd)}"
  echo "CONDA_PREFIX: ${CONDA_PREFIX}"
  echo "Python: $(command -v python)"
  echo "BoltzGen: $(command -v boltzgen)"
  echo "CUDA_VISIBLE_DEVICES: ${CUDA_VISIBLE_DEVICES:-0}"

  if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi || echo "nvidia-smi is available but failed to query the NVIDIA driver."
  else
    echo "nvidia-smi is not available on this host."
  fi

  python -c 'import torch; print("torch", torch.__version__, "cuda available:", torch.cuda.is_available(), "device:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none")'
}

boltzgen_csv_quote() {
  local value="${1:-}"
  value="${value//\"/\"\"}"
  printf '"%s"' "${value}"
}

boltzgen_count_files() {
  local dir="${1}"
  local pattern="${2}"
  if [[ -d "${dir}" ]]; then
    find "${dir}" -type f -name "${pattern}" 2>/dev/null | wc -l | tr -d ' '
  else
    printf '0'
  fi
}

boltzgen_csv_data_rows() {
  local csv="${1}"
  if [[ -f "${csv}" ]]; then
    awk 'END { if (NR > 0) print NR - 1; else print 0 }' "${csv}"
  else
    printf '0'
  fi
}

boltzgen_setup_logging() {
  mkdir -p "${LOG_DIR}"
  touch "${LOG_FILE}"
  exec > >(stdbuf -oL tee -a "${LOG_FILE}") 2>&1
  echo "=== BoltzGen local run started at $(date --iso-8601=seconds) ==="
  echo "Log file: ${LOG_FILE}"
}

boltzgen_write_progress_snapshot() {
  local status="${1:-running}"
  local progress_dir="${PROGRESS_DIR}"
  local latest_csv="${progress_dir}/progress_latest.csv"
  local history_csv="${progress_dir}/progress_history.csv"
  local run_dir="${OUTDIR}/run"
  local final_ranked_dir="${run_dir}/final_ranked_designs"
  local all_metrics="${final_ranked_dir}/all_designs_metrics.csv"
  local final_metrics=""

  mkdir -p "${progress_dir}"
  if [[ -d "${final_ranked_dir}" ]]; then
    final_metrics="$(find "${final_ranked_dir}" -maxdepth 1 -type f -name 'final_designs_metrics_*.csv' 2>/dev/null | sort | tail -n 1 || true)"
  fi

  local timestamp raw_cifs inverse_folded_cifs refold_cifs final_cifs all_metric_rows final_metric_rows
  timestamp="$(date --iso-8601=seconds)"
  raw_cifs="$(boltzgen_count_files "${run_dir}/intermediate_designs" '*.cif')"
  inverse_folded_cifs="$(boltzgen_count_files "${run_dir}/intermediate_designs_inverse_folded" '*.cif')"
  refold_cifs="$(boltzgen_count_files "${run_dir}/intermediate_designs_inverse_folded/refold_cif" '*.cif')"
  final_cifs="$(boltzgen_count_files "${final_ranked_dir}" '*.cif')"
  all_metric_rows="$(boltzgen_csv_data_rows "${all_metrics}")"
  final_metric_rows="$(boltzgen_csv_data_rows "${final_metrics}")"

  local header row
  header='timestamp,status,run_name,outdir,num_designs,budget,raw_cif_count,inverse_folded_cif_count,refold_cif_count,final_cif_count,all_designs_metrics_rows,final_designs_metrics_rows,latest_metrics_csv,log_file'
  row="$(boltzgen_csv_quote "${timestamp}"),$(boltzgen_csv_quote "${status}"),$(boltzgen_csv_quote "${RUN_NAME}"),$(boltzgen_csv_quote "${OUTDIR}"),${NUM_DESIGNS},${BUDGET},${raw_cifs},${inverse_folded_cifs},${refold_cifs},${final_cifs},${all_metric_rows},${final_metric_rows},$(boltzgen_csv_quote "${final_metrics:-${all_metrics}}"),$(boltzgen_csv_quote "${LOG_FILE}")"

  printf '%s\n%s\n' "${header}" "${row}" > "${latest_csv}"
  if [[ ! -f "${history_csv}" ]]; then
    printf '%s\n' "${header}" > "${history_csv}"
  fi
  printf '%s\n' "${row}" >> "${history_csv}"

  if [[ -f "${all_metrics}" ]]; then
    cp -f "${all_metrics}" "${progress_dir}/all_designs_metrics_latest.csv"
  fi
  if [[ -n "${final_metrics}" && -f "${final_metrics}" ]]; then
    cp -f "${final_metrics}" "${progress_dir}/final_designs_metrics_latest.csv"
  fi
}

boltzgen_start_progress_monitor() {
  if [[ "${DRY_RUN:-0}" == "1" ]]; then
    return 0
  fi

  (
    while true; do
      boltzgen_write_progress_snapshot "running"
      sleep "${PROGRESS_INTERVAL}"
    done
  ) &
  PROGRESS_MONITOR_PID="$!"
}

boltzgen_stop_progress_monitor() {
  local status="${1:-finished}"
  if [[ -n "${PROGRESS_MONITOR_PID:-}" ]]; then
    kill "${PROGRESS_MONITOR_PID}" >/dev/null 2>&1 || true
    wait "${PROGRESS_MONITOR_PID}" 2>/dev/null || true
  fi
  boltzgen_write_progress_snapshot "${status}"
}

boltzgen_require_cuda() {
  if [[ "${DRY_RUN:-0}" == "1" || "${REQUIRE_CUDA:-1}" != "1" ]]; then
    return 0
  fi

  python - <<-'PY'
import sys
import torch

if not torch.cuda.is_available():
    print("CUDA is required for this local BoltzGen run, but torch.cuda.is_available() is false.", file=sys.stderr)
    sys.exit(1)
print(f"Using CUDA device: {torch.cuda.get_device_name(0)}")
PY
}

boltzgen_absolute_path() {
  local path="${1:?path required}"
  local dir base

  if [[ -d "${path}" ]]; then
    (cd -- "${path}" && pwd -P)
    return 0
  fi

  dir="$(dirname -- "${path}")"
  base="$(basename -- "${path}")"
  (cd -- "${dir}" && printf '%s/%s\n' "$(pwd -P)" "${base}")
}

boltzgen_find_local_artifact() {
  local filename="${1:?filename required}"
  local artifact_kind="${2:?artifact kind required}"
  shift 2

  local candidate search_root
  for candidate in "$@"; do
    [[ -n "${candidate}" && -f "${candidate}/${filename}" ]] && {
      boltzgen_absolute_path "${candidate}/${filename}"
      return 0
    }
    [[ -n "${candidate}" && -f "${candidate}" && "$(basename "${candidate}")" == "${filename}" ]] && {
      boltzgen_absolute_path "${candidate}"
      return 0
    }
  done

  if [[ "${artifact_kind}" == "model" ]]; then
    search_root="${CACHE_DIR}/models--boltzgen--boltzgen-1/snapshots"
  else
    search_root="${CACHE_DIR}/datasets--boltzgen--inference-data/snapshots"
  fi

  if [[ -d "${search_root}" ]]; then
    while IFS= read -r candidate; do
      if [[ -f "${candidate}" ]]; then
        boltzgen_absolute_path "${candidate}"
        return 0
      fi
    done < <(find -L "${search_root}" -maxdepth 2 -type f -name "${filename}" | sort)
  fi

  return 1
}

boltzgen_require_local_artifact() {
  local label="${1:?label required}"
  local filename="${2:?filename required}"
  local artifact_kind="${3:?artifact kind required}"
  local explicit_path="${4:-}"
  shift 4

  if [[ -n "${explicit_path}" ]]; then
    if [[ -f "${explicit_path}" || -d "${explicit_path}" ]]; then
      boltzgen_absolute_path "${explicit_path}"
      return 0
    fi
    echo "Missing ${label}: ${explicit_path}" >&2
    return 1
  fi

  if boltzgen_find_local_artifact "${filename}" "${artifact_kind}" "$@"; then
    return 0
  fi

  echo "Missing ${label}: expected ${filename}" >&2
  echo "Searched local checkpoint/data directories and ${CACHE_DIR}" >&2
  return 1
}

boltzgen_configure_local_artifacts() {
  : "${BOLTZGEN_CHECKPOINT_DIR:=${WORKDIR}/checkpoints}"
  : "${BOLTZGEN_MODEL_DIR:=${BOLTZGEN_CHECKPOINT_DIR}/boltzgen-1}"
  : "${BOLTZGEN_DATA_DIR:=${BOLTZGEN_CHECKPOINT_DIR}/inference-data}"

  local model_dirs=(
    "${BOLTZGEN_MODEL_DIR}"
    "${BOLTZGEN_CHECKPOINT_DIR}"
    "${WORKDIR}/models"
    "${WORKDIR}/data"
    "${CACHE_DIR}"
  )
  local data_dirs=(
    "${BOLTZGEN_DATA_DIR}"
    "${BOLTZGEN_CHECKPOINT_DIR}"
    "${WORKDIR}/data"
    "${CACHE_DIR}"
  )

  DESIGN_CHECKPOINT_ARGS=()
  if [[ -n "${BOLTZGEN_DESIGN_CHECKPOINTS:-}" ]]; then
    local checkpoint
    read -r -a DESIGN_CHECKPOINT_ARGS <<< "${BOLTZGEN_DESIGN_CHECKPOINTS}"
    for checkpoint in "${DESIGN_CHECKPOINT_ARGS[@]}"; do
      if [[ ! -f "${checkpoint}" ]]; then
        echo "Missing design checkpoint from BOLTZGEN_DESIGN_CHECKPOINTS: ${checkpoint}" >&2
        return 1
      fi
    done
  else
    local diverse_checkpoint adherence_checkpoint
    diverse_checkpoint="$(boltzgen_find_local_artifact "boltzgen1_diverse.ckpt" "model" "${model_dirs[@]}" || true)"
    adherence_checkpoint="$(boltzgen_find_local_artifact "boltzgen1_adherence.ckpt" "model" "${model_dirs[@]}" || true)"

    [[ -n "${BOLTZGEN_DESIGN_DIVERSE_CHECKPOINT:-}" ]] && diverse_checkpoint="${BOLTZGEN_DESIGN_DIVERSE_CHECKPOINT}"
    [[ -n "${BOLTZGEN_DESIGN_ADHERENCE_CHECKPOINT:-}" ]] && adherence_checkpoint="${BOLTZGEN_DESIGN_ADHERENCE_CHECKPOINT}"

    if [[ -n "${BOLTZGEN_DESIGN_DIVERSE_CHECKPOINT:-}" && ! -f "${diverse_checkpoint}" ]]; then
      echo "Missing design-diverse checkpoint: ${diverse_checkpoint}" >&2
      return 1
    fi
    if [[ -n "${BOLTZGEN_DESIGN_ADHERENCE_CHECKPOINT:-}" && ! -f "${adherence_checkpoint}" ]]; then
      echo "Missing design-adherence checkpoint: ${adherence_checkpoint}" >&2
      return 1
    fi

    if [[ -n "${diverse_checkpoint}" && -f "${diverse_checkpoint}" ]]; then
      DESIGN_CHECKPOINT_ARGS+=("$(boltzgen_absolute_path "${diverse_checkpoint}")")
    fi
    if [[ -n "${adherence_checkpoint}" && -f "${adherence_checkpoint}" ]]; then
      DESIGN_CHECKPOINT_ARGS+=("$(boltzgen_absolute_path "${adherence_checkpoint}")")
    fi

    if ((${#DESIGN_CHECKPOINT_ARGS[@]} == 0)); then
      echo "Missing design checkpoints: expected boltzgen1_diverse.ckpt and/or boltzgen1_adherence.ckpt" >&2
      echo "Set BOLTZGEN_DESIGN_CHECKPOINTS or place checkpoints under ${BOLTZGEN_MODEL_DIR}." >&2
      return 1
    fi
    if ((${#DESIGN_CHECKPOINT_ARGS[@]} == 1)); then
      echo "Only one local design checkpoint was found; BoltzGen will use that checkpoint for all designs."
    fi
  fi

  local missing_artifacts=0
  INVERSE_FOLD_CHECKPOINT_PATH="$(boltzgen_require_local_artifact "inverse-fold checkpoint" "boltzgen1_ifold.ckpt" "model" "${BOLTZGEN_INVERSE_FOLD_CHECKPOINT:-}" "${model_dirs[@]}")" || missing_artifacts=1
  FOLDING_CHECKPOINT_PATH="$(boltzgen_require_local_artifact "folding checkpoint" "boltz2_conf_final.ckpt" "model" "${BOLTZGEN_FOLDING_CHECKPOINT:-}" "${model_dirs[@]}")" || missing_artifacts=1
  AFFINITY_CHECKPOINT_PATH="$(boltzgen_require_local_artifact "affinity checkpoint" "boltz2_aff.ckpt" "model" "${BOLTZGEN_AFFINITY_CHECKPOINT:-}" "${model_dirs[@]}")" || missing_artifacts=1
  MOLDIR_PATH="$(boltzgen_require_local_artifact "molecule data archive" "mols.zip" "dataset" "${BOLTZGEN_MOLDIR:-}" "${data_dirs[@]}")" || missing_artifacts=1

  if [[ "${missing_artifacts}" -ne 0 ]]; then
    return 1
  fi

  echo "Local artifacts:"
  printf '  design checkpoint: %s\n' "${DESIGN_CHECKPOINT_ARGS[@]}"
  echo "  inverse-fold checkpoint: ${INVERSE_FOLD_CHECKPOINT_PATH}"
  echo "  folding checkpoint: ${FOLDING_CHECKPOINT_PATH}"
  echo "  affinity checkpoint: ${AFFINITY_CHECKPOINT_PATH}"
  echo "  molecule data archive: ${MOLDIR_PATH}"
  echo "  HF_HUB_OFFLINE: ${HF_HUB_OFFLINE}"
}

boltzgen_local_run() {
  RUN_NAME="${1:?run name required}"
  NUM_DESIGNS="${2:?num designs required}"
  BUDGET="${3:?budget required}"
  local reuse="${4:-false}"

  : "${PROTOCOL:=protein-anything}"
  : "${BOLTZGEN_DEVICES:=1}"
  : "${CUDA_VISIBLE_DEVICES:=0}"
  : "${PROGRESS_INTERVAL:=60}"

  export CUDA_VISIBLE_DEVICES

  LOG_DIR="${LOG_DIR:-${OUTDIR}/logs}"
  PROGRESS_DIR="${PROGRESS_DIR:-${OUTDIR}/progress}"
  LOG_FILE="${LOG_FILE:-${LOG_DIR}/${RUN_NAME}.log}"

  mkdir -p "${OUTDIR}" "${CACHE_DIR}" "${LOG_DIR}" "${PROGRESS_DIR}"
  boltzgen_setup_logging

  echo "Run profile: ${RUN_NAME}"
  echo "Design spec: ${DESIGN_SPEC}"
  echo "Output dir: ${OUTDIR}"
  echo "Cache dir: ${CACHE_DIR}"
  echo "Progress latest CSV: ${PROGRESS_DIR}/progress_latest.csv"
  echo "Progress history CSV: ${PROGRESS_DIR}/progress_history.csv"

  if [[ ! -f "${DESIGN_SPEC}" ]]; then
    echo "Design spec does not exist: ${DESIGN_SPEC}" >&2
    boltzgen_write_progress_snapshot "missing_design_spec"
    return 1
  fi

  boltzgen_print_diagnostics
  if ! boltzgen_require_cuda; then
    boltzgen_write_progress_snapshot "missing_cuda"
    return 1
  fi
  if ! boltzgen_configure_local_artifacts; then
    boltzgen_write_progress_snapshot "missing_local_artifacts"
    return 1
  fi

  local args=(
    boltzgen run "${DESIGN_SPEC}"
    --output "${OUTDIR}/run"
    --protocol "${PROTOCOL}"
    --num_designs "${NUM_DESIGNS}"
    --budget "${BUDGET}"
    --devices "${BOLTZGEN_DEVICES}"
    --cache "${CACHE_DIR}"
    --moldir "${MOLDIR_PATH}"
    --design_checkpoints "${DESIGN_CHECKPOINT_ARGS[@]}"
    --inverse_fold_checkpoint "${INVERSE_FOLD_CHECKPOINT_PATH}"
    --folding_checkpoint "${FOLDING_CHECKPOINT_PATH}"
    --affinity_checkpoint "${AFFINITY_CHECKPOINT_PATH}"
  )
  if [[ "${reuse}" == "true" ]]; then
    args+=(--reuse)
  fi

  echo "Command: ${args[*]}"
  boltzgen_write_progress_snapshot "starting"

  if [[ "${DRY_RUN:-0}" == "1" ]]; then
    echo "DRY_RUN=1: command was validated but not executed."
    boltzgen --version
    boltzgen run --help >/dev/null
    boltzgen_write_progress_snapshot "dry_run_completed"
    return 0
  fi

  boltzgen_start_progress_monitor
  set +e
  "${args[@]}"
  local exit_code="$?"
  set -e

  if [[ "${exit_code}" -eq 0 ]]; then
    boltzgen_stop_progress_monitor "completed"
  else
    boltzgen_stop_progress_monitor "failed"
  fi

  echo "=== BoltzGen local run finished at $(date --iso-8601=seconds) with exit code ${exit_code} ==="
  return "${exit_code}"
}
