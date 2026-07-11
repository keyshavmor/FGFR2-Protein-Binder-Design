#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

BOLTZGEN_INPUT_ROOT="${BOLTZGEN_INPUT_ROOT:-$(cd "${NOWHEY_ROOT}/../.." && pwd)/BoltzGen-FGFR2}"
TARGET_PDB="${TARGET_PDB:-1DJS.pdb}"
OFFTARGET_PDB="${OFFTARGET_PDB:-1EVT.pdb}"

activate_nowhey_env nowhey-orchestrator
ensure_model_store
cd "${NOWHEY_ROOT}"

"$(python_bin)" scripts/02_prepare_receptors.py \
  --root "${NOWHEY_ROOT}" \
  --receptors-dir "${BOLTZGEN_INPUT_ROOT}" \
  --fgfr2-pdb "${TARGET_PDB}" \
  --fgfr1-pdb "${OFFTARGET_PDB}"
