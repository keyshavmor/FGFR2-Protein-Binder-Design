#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMMON=("--root" "$ROOT")
RECEPTORS="$(cd "$ROOT/../.." && pwd)/BoltzGen-FGFR2"
TARGET="1DJS.pdb"
OFFTARGET="1EVT.pdb"
MODE="sprint"
NUM_BACKBONES="200"
MPNN="4"
FGFR2_BUDGET="250"
FGFR1_BUDGET="100"
DRY_ARGS=()
CLEAN_RESULTS="false"
RUN_TS="$(date -u +%Y%m%dT%H%M%SZ)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root) ROOT="$(realpath "$2")"; COMMON=("--root" "$ROOT"); shift 2 ;;
    --receptors) RECEPTORS="$(realpath "$2")"; shift 2 ;;
    --target-pdb) TARGET="$2"; shift 2 ;;
    --offtarget-pdb) OFFTARGET="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --num-backbones) NUM_BACKBONES="$2"; shift 2 ;;
    --mpnn-seqs-per-backbone) MPNN="$2"; shift 2 ;;
    --fgfr2-score-budget) FGFR2_BUDGET="$2"; shift 2 ;;
    --fgfr1-score-budget) FGFR1_BUDGET="$2"; shift 2 ;;
    --dry-run) DRY_ARGS=(--dry-run); shift ;;
    --clean-results) CLEAN_RESULTS="true"; shift ;;
    --force) COMMON+=(--force); shift ;;
    --preflight-only) COMMON+=(--preflight-only); shift ;;
    --no-stage-env) COMMON+=(--no-stage-env); shift ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

cd "$ROOT"
if [[ "$CLEAN_RESULTS" == "true" ]]; then
  for rel in results work logs; do
    target="$(realpath -m "$ROOT/$rel")"
    case "$target" in
      "$ROOT/$rel") rm -rf "$target" ;;
      *) echo "Unsafe cleanup target: $target" >&2; exit 1 ;;
    esac
  done
fi
mkdir -p logs/stages logs/designs logs/commands results/status work
TOP_LOG="logs/stage_pipeline_progress_${RUN_TS}.log"
ln -sf "stage_pipeline_progress_${RUN_TS}.log" logs/stage_pipeline_progress_latest.log
exec > >(tee -a "$TOP_LOG") 2>&1
echo "[NOWHEY-STAGES] progress log: $ROOT/$TOP_LOG"
echo "[NOWHEY-STAGES] started: $RUN_TS"

COMMAND_USED="stage_pipelines/run_all_stages.sh --receptors ${RECEPTORS} --target-pdb ${TARGET} --offtarget-pdb ${OFFTARGET} --mode ${MODE} --num-backbones ${NUM_BACKBONES} --mpnn-seqs-per-backbone ${MPNN} --fgfr2-score-budget ${FGFR2_BUDGET} --fgfr1-score-budget ${FGFR1_BUDGET}"

"$ROOT/stage_pipelines/00_setup.sh" "${COMMON[@]}" "${DRY_ARGS[@]}"
"$ROOT/stage_pipelines/01_prepare_hotspots.sh" "${COMMON[@]}" "${DRY_ARGS[@]}" --receptors "$RECEPTORS" --target-pdb "$TARGET" --offtarget-pdb "$OFFTARGET"
"$ROOT/stage_pipelines/02_rfdiffusion.sh" "${COMMON[@]}" "${DRY_ARGS[@]}" --mode "$MODE" --num-backbones "$NUM_BACKBONES"
"$ROOT/stage_pipelines/03_proteinmpnn.sh" "${COMMON[@]}" "${DRY_ARGS[@]}" --mode "$MODE" --mpnn-seqs-per-backbone "$MPNN" --fgfr2-score-budget "$FGFR2_BUDGET"
"$ROOT/stage_pipelines/04_colabfold_fgfr2.sh" "${COMMON[@]}" "${DRY_ARGS[@]}"
"$ROOT/stage_pipelines/05_metrics_fgfr1.sh" "${COMMON[@]}" "${DRY_ARGS[@]}" --fgfr1-score-budget "$FGFR1_BUDGET"
"$ROOT/stage_pipelines/06_rank_export.sh" "${COMMON[@]}" "${DRY_ARGS[@]}" --command "$COMMAND_USED"

echo "[NOWHEY-STAGES] finished"
