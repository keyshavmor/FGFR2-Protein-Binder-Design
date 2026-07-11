#!/bin/bash
#SBATCH --job-name=pd-realprot
#SBATCH --partition=lrz-v100x2
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH --time=00:20:00
#SBATCH --output=logs/smoke_realprot_%j.out
#SBATCH --error=logs/smoke_realprot_%j.err

set -euo pipefail
cd /dss/dsshome1/0E/ge54max3/protein_design
mkdir -p logs

export PROTENIX_ROOT_DIR=/dss/dsshome1/0E/ge54max3/protein_design/.protenix_cache
export TORCH_EXTENSIONS_DIR=/dss/dsshome1/0E/ge54max3/protein_design/.torch_ext
export PATH=/dss/dsshome1/0E/ge54max3/protein_design/.venv/bin:$PATH

echo "node=$(hostname) date=$(date -Is)"
nvidia-smi -L
time .venv/bin/python scripts/smoke_real_protenix.py
