#!/bin/bash
#SBATCH --job-name=pd-nvcc
#SBATCH --partition=lrz-v100x2
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH --time=00:05:00
#SBATCH --output=logs/probe_nvcc_%j.out
#SBATCH --error=logs/probe_nvcc_%j.err

set -u
echo "node=$(hostname)"
echo "--- /usr/local/cuda-12.2 contents ---"
ls -la /usr/local/cuda-12.2/ 2>&1
ls /usr/local/cuda-12.2/bin/ 2>&1 || echo "(no bin dir)"
ls /usr/local/cuda-12.2/include/ 2>&1 | head -10 || echo "(no include dir)"
echo "--- find nvcc anywhere ---"
timeout 60 find / -name nvcc -type f 2>/dev/null | head -10
echo "--- find any CUDA install with bin/ ---"
timeout 60 find / -maxdepth 6 -type d -name "cuda*" 2>/dev/null | head -20
echo "--- /sw, /software, /apps, /lrz, /opt/cluster ---"
for p in /sw /software /apps /lrz /opt/cluster /usr/lib/nvidia-cuda-toolkit /opt/cuda; do
  [ -e "$p" ] && echo "EXISTS: $p" && ls "$p" 2>&1 | head -10
done
echo "--- apptainer/singularity? ---"
which apptainer singularity 2>&1 || true
echo "--- pip nvcc location ---"
ls /dss/dsshome1/0E/ge54max3/protein_design/.venv/lib/python3.11/site-packages/nvidia/cuda_nvcc/bin/ 2>&1 || true
echo "DONE"
