#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

activate_nowhey_env nowhey-orchestrator
cd "${NOWHEY_ROOT}"

"$(python_bin)" scripts/03_align_fgfr2_fgfr1.py --root "${NOWHEY_ROOT}"
"$(python_bin)" scripts/04_discover_selective_hotspots.py --root "${NOWHEY_ROOT}"
"$(python_bin)" scripts/05_make_pymol_hotspot_scripts.py --root "${NOWHEY_ROOT}"
