#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_NAME="${PXDESIGN_IMAGE:-proteinix-pxdesign:local}"

cd "${ROOT_DIR}"

if [ ! -d "external/PXDesign/.git" ]; then
  git clone https://github.com/bytedance/PXDesign.git external/PXDesign
fi

docker build -t "${IMAGE_NAME}" -f Dockerfile.pxdesign-local .

docker run --rm --gpus all \
  --ipc=host \
  --shm-size=64g \
  -v "${ROOT_DIR}:/workspace" \
  -w /workspace \
  -e PROTENIX_DATA_ROOT_DIR=/workspace/external/PXDesign/release_data/ccd_cache \
  -e TOOL_WEIGHTS_ROOT=/workspace/external/PXDesign/tool_weights \
  "${IMAGE_NAME}" \
  pxdesign pipeline --help >/dev/null

echo "PXDesign Docker image is ready: ${IMAGE_NAME}"
echo "Next required PXDesign step: bin/download_pxdesign_weights.sh"
