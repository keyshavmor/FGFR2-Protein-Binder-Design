#!/bin/bash
#SBATCH --job-name=pd-probe
#SBATCH --partition=lrz-v100x2
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH --time=00:05:00
#SBATCH --output=logs/probe_cuda_%j.out
#SBATCH --error=logs/probe_cuda_%j.err

set -u
echo "node=$(hostname)"
echo "--- env CUDA-related ---"
env | grep -iE "cuda|nvidia" || echo "(none)"
echo "--- which nvcc ---"
which nvcc 2>&1 || true
nvcc --version 2>&1 || true
echo "--- common CUDA install paths ---"
for p in /usr/local/cuda* /opt/cuda* /opt/nvidia* /usr/lib/cuda /etc/lmod /etc/modules /etc/spack* /sw /software /apps /lrz; do
    if [ -e "$p" ]; then echo "EXISTS: $p"; ls -d $p 2>/dev/null | head -5; fi
done
echo "--- find nvcc (bounded) ---"
timeout 30 find /usr /opt /sw /software /apps /lrz /dss -maxdepth 6 -name nvcc -type f 2>/dev/null | head -10
echo "--- ldconfig | cuda ---"
ldconfig -p 2>/dev/null | grep -i cuda | head -10
echo "--- module command ---"
type module 2>&1 || true
which module || true
ls /etc/modules-* 2>/dev/null
ls /usr/share/modules 2>/dev/null
echo "--- /opt contents ---"
ls /opt 2>/dev/null
echo "--- nvidia-smi ---"
nvidia-smi -L
echo "DONE"
