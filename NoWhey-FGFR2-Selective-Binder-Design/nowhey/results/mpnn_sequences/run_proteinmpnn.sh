#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
PYTHON_BIN="${PROTEINMPNN_PYTHON:-python}"
mkdir -p results/mpnn_sequences/proteinmpnn_out
for pdb in results/rfdiffusion_backbones/*.pdb; do
  [[ -f "$pdb" ]] || continue
  "${PYTHON_BIN}" external/ProteinMPNN/protein_mpnn_run.py \
    --pdb_path "$pdb" \
    --pdb_path_chains B \
    --path_to_model_weights model_store/proteinmpnn \
    --use_soluble_model \
    --model_name v_48_020 \
    --num_seq_per_target 1 \
    --sampling_temp "0.1 0.2 0.3" \
    --out_folder results/mpnn_sequences/proteinmpnn_out
done
