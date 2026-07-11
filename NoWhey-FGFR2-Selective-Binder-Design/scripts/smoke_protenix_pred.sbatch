#!/bin/bash
#SBATCH --job-name=pd-protenix
#SBATCH --partition=lrz-v100x2
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH --time=00:45:00
#SBATCH --output=logs/protenix_pred_%j.out
#SBATCH --error=logs/protenix_pred_%j.err

set -euo pipefail
cd /dss/dsshome1/0E/ge54max3/protein_design
mkdir -p logs .protenix_cache .torch_ext outputs/smoke_protenix

export PROTENIX_ROOT_DIR=/dss/dsshome1/0E/ge54max3/protein_design/.protenix_cache
export TORCH_EXTENSIONS_DIR=/dss/dsshome1/0E/ge54max3/protein_design/.torch_ext
export CUDA_HOME=/usr/local/cuda-12.2
export PATH=/dss/dsshome1/0E/ge54max3/protein_design/.venv/bin:$CUDA_HOME/bin:$PATH
export LD_LIBRARY_PATH=$CUDA_HOME/lib64:${LD_LIBRARY_PATH:-}

echo "node=$(hostname)  date=$(date -Is)"
nvidia-smi -L

# Single-chain mini smoke input. No MSA, no template. ~50 residues.
mkdir -p outputs/smoke_protenix
cat > outputs/smoke_protenix/input.json <<'EOF'
[{
  "name": "smoke",
  "sequences": [
    {
      "proteinChain": {
        "sequence": "MKAIFVLNAQHDEAVDNVKEALAAVRAAQGSGRDFRYSAGLNLLLPDTHTAYR",
        "count": 1,
        "id": ["A"]
      }
    }
  ]
}]
EOF

echo "--- protenix pred ---"
time protenix pred \
  -i outputs/smoke_protenix/input.json \
  -o outputs/smoke_protenix \
  -s 42 \
  -n protenix_mini_default_v0.5.0 \
  --use_msa false \
  --use_template false 2>&1

echo "--- output tree ---"
find outputs/smoke_protenix -maxdepth 4 -type f | head -30
echo "DONE"
