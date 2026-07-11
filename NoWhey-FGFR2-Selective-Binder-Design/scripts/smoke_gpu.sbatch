#!/bin/bash
#SBATCH --job-name=pd-smoke
#SBATCH --partition=lrz-v100x2
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH --time=00:10:00
#SBATCH --output=logs/smoke_gpu_%j.out
#SBATCH --error=logs/smoke_gpu_%j.err

set -euo pipefail
cd /dss/dsshome1/0E/ge54max3/protein_design
mkdir -p logs

PY=.venv/bin/python
echo "node=$(hostname)  date=$(date -Is)"

$PY - <<'PYEOF'
import torch
print("torch:", torch.__version__)
print("cuda available:", torch.cuda.is_available())
print("device count:", torch.cuda.device_count())
if torch.cuda.is_available():
    print("device 0:", torch.cuda.get_device_name(0))
    print("capability:", torch.cuda.get_device_capability(0))

# Protenix import on GPU
import protenix
print("protenix:", getattr(protenix, "version", "?"))

# Try the cuequivariance kernel that Protenix needs
try:
    import cuequivariance_ops_torch  # noqa: F401
    print("cuequivariance_ops_torch: OK")
except Exception as e:
    print("cuequivariance_ops_torch: FAIL", type(e).__name__, str(e)[:200])

# SolubleMPNN forward on GPU
from protein_design.adapters.soluble_mpnn_real import RealSolubleMPNN
torch.manual_seed(0)
coords = (torch.randn(25, 4, 3) * 3.0).cuda()
m = RealSolubleMPNN(proteinmpnn_repo="third_party/ProteinMPNN", device="cuda", seed=0)
lp = m.logprobs(coords)
print("solublempnn shape:", tuple(lp.shape), "rowsum:", float(lp.exp().sum(-1).mean()))
print("DONE")
PYEOF
