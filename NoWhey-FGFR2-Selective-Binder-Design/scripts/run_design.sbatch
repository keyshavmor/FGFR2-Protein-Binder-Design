#!/bin/bash
# Production design run: 4 designs against configs/2lgv.yaml on a V100.
# Override --target / --n-designs / --binder-length / --out via sbatch --export
# or by editing this file.
#SBATCH --job-name=pd-design
#SBATCH --partition=lrz-v100x2
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH --time=02:00:00
#SBATCH --output=logs/design_%j.out
#SBATCH --error=logs/design_%j.err

set -euo pipefail
cd /dss/dsshome1/0E/ge54max3/protein_design
mkdir -p logs outputs

export PROTENIX_ROOT_DIR=/dss/dsshome1/0E/ge54max3/protein_design/.protenix_cache
export TORCH_EXTENSIONS_DIR=/dss/dsshome1/0E/ge54max3/protein_design/.torch_ext
export PATH=/dss/dsshome1/0E/ge54max3/protein_design/.venv/bin:$PATH

CKPT="$PROTENIX_ROOT_DIR/checkpoint/protenix_mini_default_v0.5.0.pt"
echo "node=$(hostname) date=$(date -Is)"
nvidia-smi -L

time pd-hallucinate \
  --target "${TARGET:-configs/2lgv.yaml}" \
  --protenix-weights "$CKPT" \
  --proteinmpnn-repo third_party/ProteinMPNN \
  --n-designs "${N_DESIGNS:-4}" \
  --binder-length "${BINDER_LENGTH:-50}" \
  --out "outputs/design_${SLURM_JOB_ID}" \
  --device cuda \
  --seed "${SEED:-42}"
