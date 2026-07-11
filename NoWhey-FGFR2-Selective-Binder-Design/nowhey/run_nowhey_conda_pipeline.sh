#!/usr/bin/env bash
# Canonical NoWhey launcher.  Each block delegates to a task-specific
# launcher that activates its own conda environment unless --skip-conda is used.

set -euo pipefail

NOWHEY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOLTZGEN_INPUT_ROOT="$(cd "${NOWHEY_ROOT}/../.." && pwd)/BoltzGen-FGFR2"
MODE="sprint"
NUM_BACKBONES="200"
MPNN_SEQS_PER_BACKBONE="4"
FGFR2_SCORE_BUDGET="250"
FGFR1_SCORE_BUDGET="100"
TOP_N="50"
CLEAN_RESULTS="0"

usage() {
  cat <<'USAGE'
Usage: bash run_nowhey_conda_pipeline.sh [options]

Options:
  --boltzgen-input-root PATH   Folder containing 1DJS.pdb, 1EVT.pdb, 1DJS.cif
  --mode sprint|standard|production|strict50
  --num-backbones N
  --mpnn-seqs-per-backbone N
  --fgfr2-score-budget N
  --fgfr1-score-budget N
  --top-n N
  --dry-run                   Validate commands and contracts without model execution
  --smoke                     Use deterministic mock model outputs end-to-end
  --clean-results             Remove previous nowhey results/logs/work before running
  --skip-conda                Use current Python instead of activating conda envs
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --boltzgen-input-root) BOLTZGEN_INPUT_ROOT="$(realpath "$2")"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --num-backbones) NUM_BACKBONES="$2"; shift 2 ;;
    --mpnn-seqs-per-backbone) MPNN_SEQS_PER_BACKBONE="$2"; shift 2 ;;
    --fgfr2-score-budget) FGFR2_SCORE_BUDGET="$2"; shift 2 ;;
    --fgfr1-score-budget) FGFR1_SCORE_BUDGET="$2"; shift 2 ;;
    --top-n) TOP_N="$2"; shift 2 ;;
    --dry-run) export NOWHEY_DRY_RUN=1; shift ;;
    --smoke) export NOWHEY_SMOKE=1; shift ;;
    --clean-results) CLEAN_RESULTS="1"; shift ;;
    --skip-conda) export NOWHEY_SKIP_CONDA=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

export NOWHEY_DRY_RUN="${NOWHEY_DRY_RUN:-0}"
export NOWHEY_SMOKE="${NOWHEY_SMOKE:-0}"
export NOWHEY_SKIP_CONDA="${NOWHEY_SKIP_CONDA:-0}"

export NOWHEY_ROOT BOLTZGEN_INPUT_ROOT MODE NUM_BACKBONES MPNN_SEQS_PER_BACKBONE
export FGFR2_SCORE_BUDGET FGFR1_SCORE_BUDGET TOP_N
export COMMAND_USED="bash run_nowhey_conda_pipeline.sh --boltzgen-input-root ${BOLTZGEN_INPUT_ROOT} --mode ${MODE} --num-backbones ${NUM_BACKBONES} --mpnn-seqs-per-backbone ${MPNN_SEQS_PER_BACKBONE} --fgfr2-score-budget ${FGFR2_SCORE_BUDGET} --fgfr1-score-budget ${FGFR1_SCORE_BUDGET} --top-n ${TOP_N}"

cd "${NOWHEY_ROOT}"

if [[ "${CLEAN_RESULTS}" == "1" ]]; then
  for rel in results logs work; do
    target="$(realpath -m "${NOWHEY_ROOT}/${rel}")"
    case "${target}" in
      "${NOWHEY_ROOT}/${rel}") rm -rf "${target}" ;;
      *) echo "Unsafe cleanup target: ${target}" >&2; exit 1 ;;
    esac
  done
fi

mkdir -p logs model_store/{rfdiffusion,proteinmpnn,colabfold,ipsae,boltz}
RUN_TS="$(date -u +%Y%m%dT%H%M%SZ)"
TOP_LOG="logs/nowhey_pipeline_${RUN_TS}.log"
ln -sf "nowhey_pipeline_${RUN_TS}.log" logs/nowhey_pipeline_latest.log
exec > >(tee -a "${TOP_LOG}") 2>&1

echo "[NOWHEY] root: ${NOWHEY_ROOT}"
echo "[NOWHEY] BoltzGen input root: ${BOLTZGEN_INPUT_ROOT}"
echo "[NOWHEY] mode=${MODE} backbones=${NUM_BACKBONES} mpnn=${MPNN_SEQS_PER_BACKBONE} fgfr2_budget=${FGFR2_SCORE_BUDGET} fgfr1_budget=${FGFR1_SCORE_BUDGET}"
echo "[NOWHEY] dry=${NOWHEY_DRY_RUN:-0} smoke=${NOWHEY_SMOKE:-0} skip_conda=${NOWHEY_SKIP_CONDA:-0}"

for script in \
  launchers/00_prepare_inputs.sh \
  launchers/01_hotspots.sh \
  launchers/02_rfdiffusion.sh \
  launchers/03_proteinmpnn.sh \
  launchers/04_colabfold_fgfr2.sh \
  launchers/05_colabfold_fgfr1.sh \
  launchers/06_rank_export.sh
do
  echo "[NOWHEY] running ${script}"
  bash "${script}"
done

echo "[NOWHEY] done"
echo "[NOWHEY] final report: ${NOWHEY_ROOT}/results/wetlab_packet/final_report.md"
