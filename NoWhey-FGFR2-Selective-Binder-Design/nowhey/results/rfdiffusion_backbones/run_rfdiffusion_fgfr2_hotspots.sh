#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
PYTHON_BIN="${RFDIFFUSION_PYTHON:-${PYTHON_BIN:-}}"
if [[ -z "${PYTHON_BIN}" ]]; then
  if [[ -x "envs/rfdiffusion/.venv/bin/python" ]]; then
    PYTHON_BIN="envs/rfdiffusion/.venv/bin/python"
  elif [[ -x "../.venv/bin/python" ]]; then
    PYTHON_BIN="../.venv/bin/python"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python)"
  elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
  else
    echo "ERROR: neither python nor python3 is available for RFdiffusion" >&2
    exit 127
  fi
fi
echo "[RFDIFFUSION] using Python: ${PYTHON_BIN}"
export PYTHONPATH="${PWD}/external/RFdiffusion:${PWD}/external/RFdiffusion/env/SE3Transformer:${PYTHONPATH:-}"
export DGLBACKEND="pytorch"
"${PYTHON_BIN}" - <<'PY'
import importlib.util
import sys
required = ['torch', 'hydra', 'omegaconf', 'dgl', 'e3nn', 'pyrsistent', 'rfdiffusion', 'se3_transformer']
missing = [name for name in required if importlib.util.find_spec(name) is None]
if missing:
    print('ERROR: RFdiffusion Python is missing required packages: ' + ', '.join(missing), file=sys.stderr)
    print('Install the RFdiffusion environment or set RFDIFFUSION_PYTHON=/path/to/env/bin/python.', file=sys.stderr)
    sys.exit(86)
import torch, dgl
if torch.cuda.is_available():
    try:
        graph = dgl.graph(([0], [1]), device='cuda:0')
        graph.edges()
    except Exception as exc:
        print('ERROR: DGL is installed but this build does not support CUDA.', file=sys.stderr)
        print('Install a CUDA-enabled DGL build in envs/rfdiffusion, or RFdiffusion will fail on GPU graphs.', file=sys.stderr)
        print(f'DGL CUDA error: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(87)
PY
"${PYTHON_BIN}" external/RFdiffusion/scripts/run_inference.py inference.input_pdb=results/prepared/fgfr2_1djs_hotspot_crop_24A.pdb inference.output_prefix=results/rfdiffusion_backbones/fgfr2_hotspot inference.num_designs=2 'contigmap.contigs=[A154-161/A163-182/A187-188/A190-217/A219-234/A238-264/A275-292/A309-328/A339-355/0 10-50]' 'ppi.hotspot_res=[A166,A169,A284,A285,A252,A251]' denoiser.noise_scale_ca=0.5 denoiser.noise_scale_frame=0.5 inference.ckpt_override_path=model_store/rfdiffusion/Complex_base_ckpt.pt
