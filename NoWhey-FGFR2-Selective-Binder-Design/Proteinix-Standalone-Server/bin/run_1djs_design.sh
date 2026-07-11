#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

YAML_FILE="inputs/1DJS_A0_binder50.yaml"
OUT_DIR="runs/1DJS_A0_binder50"
DEBUG_DIR="runs/1DJS_A0_binder50_debug"
N_SAMPLE="${N_SAMPLE:-10}"
DTYPE="${DTYPE:-bf16}"
USE_DEEPSPEED_EVO_ATTENTION="${USE_DEEPSPEED_EVO_ATTENTION:-True}"

bin/run_pxdesign.sh check-input --yaml "${YAML_FILE}"
bin/run_pxdesign.sh parse-target --yaml "${YAML_FILE}" -o "${DEBUG_DIR}"

bin/run_pxdesign.sh pipeline \
  --preset extended \
  -i "${YAML_FILE}" \
  -o "${OUT_DIR}" \
  --N_sample "${N_SAMPLE}" \
  --dtype "${DTYPE}" \
  --use_fast_ln True \
  --use_deepspeed_evo_attention "${USE_DEEPSPEED_EVO_ATTENTION}"
