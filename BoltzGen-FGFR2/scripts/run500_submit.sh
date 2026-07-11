#!/usr/bin/env bash
# Local CUDA BoltzGen 500-design run.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
WORKDIR="${WORKDIR:-$(cd -- "${SCRIPT_DIR}/.." && pwd)}"
DESIGN_SPEC="${DESIGN_SPEC:-${WORKDIR}/design.yaml}"
OUTDIR="${OUTDIR:-${WORKDIR}/run500}"
CACHE_DIR="${BOLTZGEN_CACHE_DIR:-${WORKDIR}/.cache/boltzgen}"

mkdir -p "${OUTDIR}" "${CACHE_DIR}"
cd "${WORKDIR}"

# shellcheck source=scripts/boltzgen_env.sh
source "${SCRIPT_DIR}/boltzgen_env.sh"

boltzgen_local_run "run500" 500 20 true
