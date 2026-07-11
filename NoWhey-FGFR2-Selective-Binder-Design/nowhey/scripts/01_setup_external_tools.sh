#!/usr/bin/env bash
set -euo pipefail

NOWHEY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python "${NOWHEY_ROOT}/scripts/01_setup_external_tools.py" --root "${NOWHEY_ROOT}" "$@"

