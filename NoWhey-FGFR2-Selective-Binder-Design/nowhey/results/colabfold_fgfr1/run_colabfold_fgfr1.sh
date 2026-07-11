#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
colabfold_batch --model-type alphafold2_multimer_v3 --num-recycle 3 --num-models 1 --num-seeds 1 /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/NoWhey-FGFR2-Selective-Binder-Design/nowhey/results/colabfold_fgfr1/candidates_for_fgfr1_colabfold_paired.fasta /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/NoWhey-FGFR2-Selective-Binder-Design/nowhey/results/colabfold_fgfr1
