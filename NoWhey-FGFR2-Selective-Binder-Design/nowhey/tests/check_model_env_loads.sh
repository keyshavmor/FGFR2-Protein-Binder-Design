#!/usr/bin/env bash
set -u

# Sequential, isolated preflight checks for the real model environments.
# This script intentionally does not download repositories, packages, or model
# weights.  It reports whether each task-specific conda environment can import
# its expected libraries and whether the model files/repos are present where the
# launchers expect them.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONDA_ROOT="${CONDA_ROOT:-/home/mandalorian/anaconda3}"
CONDA_BIN="${CONDA_BIN:-${CONDA_ROOT}/bin/conda}"
STATUS_DIR="${ROOT}/results/status"
LOG="${STATUS_DIR}/model_env_load_checks.log"

mkdir -p "${STATUS_DIR}"
mkdir -p "${ROOT}/work/numba_cache_boltz"
: > "${LOG}"

pass_count=0
fail_count=0

record() {
  printf '%s\n' "$*" | tee -a "${LOG}"
}

pass() {
  pass_count=$((pass_count + 1))
  record "PASS: $*"
}

fail() {
  fail_count=$((fail_count + 1))
  record "FAIL: $*"
}

check_path() {
  local label="$1"
  local path="$2"
  if [[ -e "${ROOT}/${path}" ]]; then
    pass "${label}: ${path}"
  else
    fail "${label}: missing ${path}"
  fi
}

check_conda_env() {
  local env_name="$1"
  local label="$2"
  local command="$3"

  record ""
  record "== ${label} (${env_name}) =="
  if [[ ! -x "${CONDA_BIN}" ]]; then
    fail "conda binary not executable: ${CONDA_BIN}"
    return
  fi

  local output
  if output="$("${CONDA_BIN}" run -n "${env_name}" bash -lc "${command}" 2>&1)"; then
    pass "${label} imports/load probe"
    record "${output}"
  else
    fail "${label} imports/load probe"
    record "${output}"
  fi
}

record "NoWhey model environment load checks"
record "root=${ROOT}"
record "conda=${CONDA_BIN}"

check_conda_env \
  "nowhey-orchestrator" \
  "orchestrator/receptor prep" \
  "python - <<'PY'
import Bio
import numpy
import pandas
print('Bio', Bio.__version__)
print('numpy', numpy.__version__)
print('pandas', pandas.__version__)
PY"

check_conda_env \
  "nowhey-rfdiffusion" \
  "RFdiffusion" \
  "python - <<'PY'
import torch
import dgl
import numpy
import hydra
import omegaconf

path = 'model_store/rfdiffusion/Complex_base_ckpt.pt'
ckpt = torch.load(path, map_location='cpu')
graph = dgl.graph(([0], [1]), device='cuda:0' if torch.cuda.is_available() else 'cpu')
print('torch', torch.__version__, 'cuda', torch.cuda.is_available())
print('dgl', dgl.__version__, 'graph_device', graph.device)
print('numpy', numpy.__version__)
print('checkpoint_keys', sorted(ckpt.keys())[:8])
PY"
check_path "RFdiffusion source" "external/RFdiffusion/scripts/run_inference.py"
check_path "RFdiffusion checkpoint" "model_store/rfdiffusion/Complex_base_ckpt.pt"

check_conda_env \
  "nowhey-proteinmpnn" \
  "ProteinMPNN" \
  "python - <<'PY'
import torch
import numpy
path = 'model_store/proteinmpnn/soluble_model_weights/v_48_020.pt'
ckpt = torch.load(path, map_location='cpu')
print('torch', torch.__version__)
print('numpy', numpy.__version__)
print('cuda', torch.cuda.is_available())
print('checkpoint_keys', sorted(ckpt.keys())[:8])
PY"
check_path "ProteinMPNN source" "external/ProteinMPNN/protein_mpnn_run.py"
check_path "ProteinMPNN soluble weights" "model_store/proteinmpnn/soluble_model_weights/v_48_020.pt"

check_conda_env \
  "nowhey-colabfold" \
  "ColabFold/AF2-Multimer" \
  "python - <<'PY'
import colabfold
import jax
from pathlib import Path

params = Path('model_store/colabfold/params')
probe = Path('results/status/colabfold_model_probe/out/tiny_probe_scores_rank_001_alphafold2_ptm_model_1_seed_000.json')
assert params.exists(), params
assert any(params.iterdir()), params
assert probe.exists(), probe
print('colabfold import OK')
print('jax', jax.__version__, 'backend', jax.default_backend(), 'devices', jax.devices())
print('probe_output', probe)
PY"
check_path "ColabFold params" "model_store/colabfold/params"

check_conda_env \
  "nowhey-ipsae" \
  "IPSAE" \
  "python - <<'PY'
import numpy
import subprocess
from pathlib import Path

json_path = Path('external/IPSAE/Example/RAF1_KSR1_MEK1_9f755_scores_alphafold2_multimer_v3_model_1_seed_000.json')
pdb_path = Path('external/IPSAE/Example/RAF1_KSR1_MEK1_9f755_unrelaxed_alphafold2_multimer_v3_model_1_seed_000.pdb')
assert json_path.exists(), json_path
assert pdb_path.exists(), pdb_path
subprocess.run(['python', 'external/IPSAE/ipsae.py', str(json_path), str(pdb_path), '15', '15'], check=True)
print('numpy', numpy.__version__)
print('ipsae example OK')
PY"
check_path "IPSAE source" "external/IPSAE/ipsae.py"

check_conda_env \
  "nowhey-reports" \
  "ranking/reporting" \
  "python - <<'PY'
import numpy
import pandas
print('numpy', numpy.__version__)
print('pandas', pandas.__version__)
PY"

check_conda_env \
  "nowhey-boltz" \
  "optional Boltz cross-check" \
  "export NUMBA_CACHE_DIR='${ROOT}/work/numba_cache_boltz'
python - <<'PY'
import boltz
import subprocess
import torch
print('boltz import OK')
print('torch', torch.__version__, 'cuda', torch.cuda.is_available())
print('numba cache dir ready')
subprocess.run(['boltz', '--help'], check=True)
PY"

record ""
record "Summary: ${pass_count} passed, ${fail_count} failed"
record "Log: ${LOG}"

if [[ "${fail_count}" -gt 0 ]]; then
  exit 1
fi
