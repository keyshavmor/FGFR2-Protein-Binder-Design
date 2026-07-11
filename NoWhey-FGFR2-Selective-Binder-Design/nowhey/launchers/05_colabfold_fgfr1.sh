#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

FGFR1_SCORE_BUDGET="${FGFR1_SCORE_BUDGET:-100}"
EXTRA_ARGS=()
[[ "${NOWHEY_DRY_RUN:-0}" == "1" ]] && EXTRA_ARGS+=(--dry-run)
[[ "${NOWHEY_SMOKE:-0}" == "1" ]] && EXTRA_ARGS+=(--mock)

activate_nowhey_env nowhey-colabfold
ensure_model_store
cd "${NOWHEY_ROOT}"

"$(python_bin)" scripts/16_fgfr1_counter_screen.py --root "${NOWHEY_ROOT}" --fgfr1-score-budget "${FGFR1_SCORE_BUDGET}" --prepare-only
"$(python_bin)" scripts/12_run_colabfold_stage.py --root "${NOWHEY_ROOT}" --screen fgfr1 "${EXTRA_ARGS[@]}"
"$(python_bin)" scripts/13_parse_colabfold_outputs.py --root "${NOWHEY_ROOT}" --screen fgfr1
"$(python_bin)" scripts/14_compute_interface_metrics.py --root "${NOWHEY_ROOT}" --screen fgfr1
"$(python_bin)" scripts/15_compute_ipsae_wrapper.py --root "${NOWHEY_ROOT}" --screen fgfr1
"$(python_bin)" scripts/16_fgfr1_counter_screen.py --root "${NOWHEY_ROOT}" --fgfr1-score-budget "${FGFR1_SCORE_BUDGET}"
