#!/usr/bin/env bash
set -euo pipefail

NOWHEY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RECEPTORS_DIR="$(cd "${NOWHEY_ROOT}/../.." && pwd)/BoltzGen-FGFR2"
TARGET_PDB="1DJS.pdb"
OFFTARGET_PDB="1EVT.pdb"
MODE="sprint"
NUM_BACKBONES="200"
MPNN_SEQS_PER_BACKBONE="4"
FGFR2_SCORE_BUDGET="250"
FGFR1_SCORE_BUDGET="100"
CLEAN_RESULTS="false"
DRY_RUN="false"
SETUP_ENVS="false"
CLONE_EXTERNALS="false"
PYTHON_BIN=""
RUN_TS="$(date -u +%Y%m%dT%H%M%SZ)"
TOP_LOG=""

usage() {
  cat <<'USAGE'
Usage: bash run_nowhey_pipeline.sh [options]

Options:
  --root PATH
  --receptors PATH
  --target-pdb FILE
  --offtarget-pdb FILE
  --mode sprint|standard|production|strict50
  --num-backbones N
  --mpnn-seqs-per-backbone N
  --fgfr2-score-budget N
  --fgfr1-score-budget N
  --clean-results
  --dry-run
  --setup-envs
  --clone-externals
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root) NOWHEY_ROOT="$(realpath "$2")"; shift 2 ;;
    --receptors) RECEPTORS_DIR="$(realpath "$2")"; shift 2 ;;
    --target-pdb) TARGET_PDB="$2"; shift 2 ;;
    --offtarget-pdb) OFFTARGET_PDB="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --num-backbones) NUM_BACKBONES="$2"; shift 2 ;;
    --mpnn-seqs-per-backbone) MPNN_SEQS_PER_BACKBONE="$2"; shift 2 ;;
    --fgfr2-score-budget) FGFR2_SCORE_BUDGET="$2"; shift 2 ;;
    --fgfr1-score-budget) FGFR1_SCORE_BUDGET="$2"; shift 2 ;;
    --clean-results) CLEAN_RESULTS="true"; shift ;;
    --dry-run) DRY_RUN="true"; shift ;;
    --setup-envs) SETUP_ENVS="true"; shift ;;
    --clone-externals) CLONE_EXTERNALS="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

if [[ ! -d "${NOWHEY_ROOT}/scripts" || ! -d "${NOWHEY_ROOT}/configs" ]]; then
  echo "ERROR: refusing to run outside a NoWhey root with scripts/ and configs/: ${NOWHEY_ROOT}" >&2
  exit 1
fi

cd "${NOWHEY_ROOT}"
mkdir -p logs/stages logs/designs logs/commands results/setup

init_top_log() {
  mkdir -p logs/stages logs/designs logs/commands
  TOP_LOG="logs/pipeline_progress_${RUN_TS}.log"
  ln -sf "pipeline_progress_${RUN_TS}.log" "logs/pipeline_progress_latest.log"
  exec > >(tee -a "${TOP_LOG}") 2>&1
  echo "[NOWHEY] Pipeline progress log: ${NOWHEY_ROOT}/${TOP_LOG}"
  echo "[NOWHEY] Started: ${RUN_TS}"
  echo "[NOWHEY] Root: ${NOWHEY_ROOT}"
  echo "[NOWHEY] Receptors: ${RECEPTORS_DIR}"
  echo "[NOWHEY] Target/off-target: ${TARGET_PDB} / ${OFFTARGET_PDB}"
  echo "[NOWHEY] Mode: ${MODE}; backbones=${NUM_BACKBONES}; mpnn_per_backbone=${MPNN_SEQS_PER_BACKBONE}; fgfr2_budget=${FGFR2_SCORE_BUDGET}; fgfr1_budget=${FGFR1_SCORE_BUDGET}; dry_run=${DRY_RUN}"
}

log_event() {
  local stage="$1"
  local status="$2"
  "${PYTHON_BIN}" - "$stage" "$status" <<'PY'
import json, sys
from datetime import datetime, timezone
stage, status = sys.argv[1], sys.argv[2]
with open("logs/pipeline_events.jsonl", "a") as handle:
    handle.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stage": stage, "status": status}) + "\n")
PY
}

run_stage() {
  local name="$1"
  shift
  local start
  start="$(date +%s)"
  log_event "$name" "start"
  echo "[STAGE] ${name} START"
  echo "[STAGE] ${name} command: $*"
  echo "[STAGE] ${name} log: ${NOWHEY_ROOT}/logs/stages/${name}.log"
  if "$@" > "logs/stages/${name}.log" 2>&1; then
    local end elapsed
    end="$(date +%s)"
    elapsed="$((end - start))"
    log_event "$name" "done"
    echo "[STAGE] ${name} DONE in ${elapsed}s"
  else
    local rc="$?"
    local end elapsed
    end="$(date +%s)"
    elapsed="$((end - start))"
    log_event "$name" "failed"
    echo "[STAGE] ${name} FAILED after ${elapsed}s with exit code ${rc}"
    echo "[STAGE] ${name} last 40 log lines:"
    tail -40 "logs/stages/${name}.log" || true
    return "${rc}"
  fi
}

deactivate_current_env() {
  if [[ -n "${VIRTUAL_ENV:-}" ]]; then
    deactivate || true
  fi
}

activate_uv_env() {
  local env_name="$1"
  deactivate_current_env
  # shellcheck disable=SC1090
  source "${NOWHEY_ROOT}/envs/${env_name}/.venv/bin/activate"
  echo "[ENV] Activated ${env_name}: ${VIRTUAL_ENV}"
}

check_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "ERROR: required command missing: $1" >&2
    exit 1
  fi
}

safe_clean() {
  local ts
  ts="$(date -u +%Y%m%dT%H%M%SZ)"
  local cleanup_tmp="/tmp/nowhey_cleanup_${ts}.log"
  for rel in results work logs; do
    local target
    target="$(realpath -m "${NOWHEY_ROOT}/${rel}")"
    case "$target" in
      "${NOWHEY_ROOT}/${rel}") ;;
      *) echo "ERROR: unsafe cleanup target ${target}" >&2; exit 1 ;;
    esac
    if [[ "$target" == "/" || "$target" == "/home" || "$target" == "/home/mandalorian" ]]; then
      echo "ERROR: refusing dangerous cleanup target ${target}" >&2
      exit 1
    fi
    echo "cleaning ${target}" >> "${cleanup_tmp}"
    rm -rf "${target}"
  done
  mkdir -p results/{setup,prepared,hotspot_discovery,rfdiffusion_backbones,mpnn_sequences,carbonara_sequences,prefilter,colabfold_fgfr2,colabfold_fgfr1,boltz,metrics,ranked,wetlab_packet} logs/{stages,designs,commands} work
  mv "${cleanup_tmp}" "logs/cleanup_${ts}.log"
}

setup_envs() {
  check_command uv
  for env_name in orchestrator pesto rfdiffusion proteinmpnn colabfold ipsae boltz reports; do
    local env_dir="${NOWHEY_ROOT}/envs/${env_name}"
    if [[ ! -d "${env_dir}/.venv" ]]; then
      echo "[ENV] creating ${env_name}"
      (cd "${env_dir}" && uv venv .venv && uv sync)
    else
      echo "[ENV] ${env_name} already exists"
    fi
  done
}

if command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  echo "ERROR: required command missing: python or python3" >&2
  exit 1
fi

if [[ "${CLEAN_RESULTS}" == "true" ]]; then
  safe_clean
fi

init_top_log

check_command git
if ! command -v wget >/dev/null 2>&1 && ! command -v curl >/dev/null 2>&1; then
  echo "ERROR: either wget or curl is required" >&2
  exit 1
fi
if ! command -v nvidia-smi >/dev/null 2>&1; then
  echo "WARN: nvidia-smi not found; setup/dry-run stages can proceed, GPU model stages may fail." >&2
fi

if [[ "${SETUP_ENVS}" == "true" ]]; then
  setup_envs
fi

CLONE_FLAG=()
if [[ "${CLONE_EXTERNALS}" == "true" ]]; then
  CLONE_FLAG=(--clone)
fi
DRY_FLAG=()
if [[ "${DRY_RUN}" == "true" ]]; then
  DRY_FLAG=(--dry-run)
fi

COMMAND_USED="bash run_nowhey_pipeline.sh --receptors ${RECEPTORS_DIR} --target-pdb ${TARGET_PDB} --offtarget-pdb ${OFFTARGET_PDB} --mode ${MODE} --num-backbones ${NUM_BACKBONES} --mpnn-seqs-per-backbone ${MPNN_SEQS_PER_BACKBONE} --fgfr2-score-budget ${FGFR2_SCORE_BUDGET} --fgfr1-score-budget ${FGFR1_SCORE_BUDGET}"

run_stage 00_analyze_codebase_deps "${PYTHON_BIN}" scripts/00_analyze_codebase_deps.py --root "${NOWHEY_ROOT}"
run_stage 01_setup_external_tools "${PYTHON_BIN}" scripts/01_setup_external_tools.py --root "${NOWHEY_ROOT}" "${CLONE_FLAG[@]}"
run_stage 02_prepare_receptors "${PYTHON_BIN}" scripts/02_prepare_receptors.py --root "${NOWHEY_ROOT}" --receptors-dir "${RECEPTORS_DIR}" --fgfr2-pdb "${TARGET_PDB}" --fgfr1-pdb "${OFFTARGET_PDB}"
run_stage 03_align_fgfr2_fgfr1 "${PYTHON_BIN}" scripts/03_align_fgfr2_fgfr1.py --root "${NOWHEY_ROOT}"
run_stage 04_discover_selective_hotspots "${PYTHON_BIN}" scripts/04_discover_selective_hotspots.py --root "${NOWHEY_ROOT}"
run_stage 05_make_pymol_hotspot_scripts "${PYTHON_BIN}" scripts/05_make_pymol_hotspot_scripts.py --root "${NOWHEY_ROOT}"
run_stage 06_make_rfdiffusion_commands "${PYTHON_BIN}" scripts/06_make_rfdiffusion_commands.py --root "${NOWHEY_ROOT}" --mode "${MODE}" --num-backbones "${NUM_BACKBONES}" "${DRY_FLAG[@]}"
run_stage 07_run_rfdiffusion_stage "${PYTHON_BIN}" scripts/07_run_rfdiffusion_stage.py --root "${NOWHEY_ROOT}" "${DRY_FLAG[@]}"
run_stage 08_run_proteinmpnn_stage "${PYTHON_BIN}" scripts/08_run_proteinmpnn_stage.py --root "${NOWHEY_ROOT}" --num-seq-per-backbone "${MPNN_SEQS_PER_BACKBONE}" "${DRY_FLAG[@]}"
run_stage 09_optional_run_carbonara_stage "${PYTHON_BIN}" scripts/09_optional_run_carbonara_stage.py --root "${NOWHEY_ROOT}"
run_stage 10_prefilter_backbones_and_sequences "${PYTHON_BIN}" scripts/10_prefilter_backbones_and_sequences.py --root "${NOWHEY_ROOT}" --mode "${MODE}" --fgfr2-score-budget "${FGFR2_SCORE_BUDGET}"
run_stage 11_make_colabfold_fastas "${PYTHON_BIN}" scripts/11_make_colabfold_fastas.py --root "${NOWHEY_ROOT}"
run_stage 12_run_colabfold_fgfr2 "${PYTHON_BIN}" scripts/12_run_colabfold_stage.py --root "${NOWHEY_ROOT}" --screen fgfr2 "${DRY_FLAG[@]}"
run_stage 13_parse_colabfold_fgfr2 "${PYTHON_BIN}" scripts/13_parse_colabfold_outputs.py --root "${NOWHEY_ROOT}" --screen fgfr2
run_stage 14_compute_fgfr2_interface_metrics "${PYTHON_BIN}" scripts/14_compute_interface_metrics.py --root "${NOWHEY_ROOT}" --screen fgfr2
run_stage 15_compute_fgfr2_ipsae "${PYTHON_BIN}" scripts/15_compute_ipsae_wrapper.py --root "${NOWHEY_ROOT}" --screen fgfr2
run_stage 16_fgfr1_counter_screen_prepare "${PYTHON_BIN}" scripts/16_fgfr1_counter_screen.py --root "${NOWHEY_ROOT}" --fgfr1-score-budget "${FGFR1_SCORE_BUDGET}" --prepare-only
run_stage 12_run_colabfold_fgfr1 "${PYTHON_BIN}" scripts/12_run_colabfold_stage.py --root "${NOWHEY_ROOT}" --screen fgfr1 "${DRY_FLAG[@]}"
run_stage 13_parse_colabfold_fgfr1 "${PYTHON_BIN}" scripts/13_parse_colabfold_outputs.py --root "${NOWHEY_ROOT}" --screen fgfr1
run_stage 14_compute_fgfr1_interface_metrics "${PYTHON_BIN}" scripts/14_compute_interface_metrics.py --root "${NOWHEY_ROOT}" --screen fgfr1
run_stage 15_compute_fgfr1_ipsae "${PYTHON_BIN}" scripts/15_compute_ipsae_wrapper.py --root "${NOWHEY_ROOT}" --screen fgfr1
run_stage 16_fgfr1_counter_screen_finalize "${PYTHON_BIN}" scripts/16_fgfr1_counter_screen.py --root "${NOWHEY_ROOT}" --fgfr1-score-budget "${FGFR1_SCORE_BUDGET}"
run_stage 17_rank_designs "${PYTHON_BIN}" scripts/17_rank_designs.py --root "${NOWHEY_ROOT}"
run_stage 18_optional_boltz_crosscheck "${PYTHON_BIN}" scripts/18_optional_boltz_crosscheck.py --root "${NOWHEY_ROOT}"
run_stage 19_make_top50_packet "${PYTHON_BIN}" scripts/19_make_top50_packet.py --root "${NOWHEY_ROOT}" --top-n 50
run_stage 20_make_final_report "${PYTHON_BIN}" scripts/20_make_final_report.py --root "${NOWHEY_ROOT}" --command "${COMMAND_USED}"

echo "[NOWHEY] Pipeline finished."
echo "[NOWHEY] Progress log: ${NOWHEY_ROOT}/${TOP_LOG}"
echo "[NOWHEY] Final report: ${NOWHEY_ROOT}/results/wetlab_packet/final_report.md"
