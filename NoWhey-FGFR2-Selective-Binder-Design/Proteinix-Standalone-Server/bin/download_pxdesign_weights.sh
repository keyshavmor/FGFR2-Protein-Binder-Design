#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_NAME="${PXDESIGN_IMAGE:-proteinix-pxdesign:local}"

cd "${ROOT_DIR}"

docker image inspect "${IMAGE_NAME}" >/dev/null

docker run --rm --gpus all \
  --ipc=host \
  --shm-size=64g \
  -v "${ROOT_DIR}:/workspace" \
  -w /workspace/external/PXDesign \
  -e PROTENIX_DATA_ROOT_DIR=/workspace/external/PXDesign/release_data/ccd_cache \
  -e TOOL_WEIGHTS_ROOT=/workspace/external/PXDesign/tool_weights \
  "${IMAGE_NAME}" \
  bash download_tool_weights.sh
