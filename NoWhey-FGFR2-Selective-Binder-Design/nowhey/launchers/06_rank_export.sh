#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

TOP_N="${TOP_N:-50}"
COMMAND_USED="${COMMAND_USED:-run_nowhey_conda_pipeline.sh}"

activate_nowhey_env nowhey-reports
cd "${NOWHEY_ROOT}"

"$(python_bin)" scripts/17_rank_designs.py --root "${NOWHEY_ROOT}"
"$(python_bin)" scripts/18_optional_boltz_crosscheck.py --root "${NOWHEY_ROOT}"
"$(python_bin)" scripts/19_make_top50_packet.py --root "${NOWHEY_ROOT}" --top-n "${TOP_N}"
"$(python_bin)" scripts/20_make_final_report.py --root "${NOWHEY_ROOT}" --command "${COMMAND_USED}"
