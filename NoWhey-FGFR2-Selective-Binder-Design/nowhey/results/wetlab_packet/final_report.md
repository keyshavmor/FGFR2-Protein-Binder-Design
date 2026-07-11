# NoWhey Final Report

These are computational candidates. No computational score guarantees binding or selectivity. Wet-lab validation against FGFR2 and FGFR1 is mandatory.

## Run Summary

- Generated backbones detected: 1
- Generated sequences passing prefilter: 0
- FGFR2-scored candidates: 2
- FGFR1-counter-screened candidates: 2
- Ranked candidates: 2
- Top-50 rows: 2

## External Tool Status


## Reproduce

`bash run_nowhey_conda_pipeline.sh --boltzgen-input-root /home/mandalorian/ETH/Bioinformatics/FGFR2-Protein-Binder-Design/BoltzGen-FGFR2 --mode sprint --num-backbones 2 --mpnn-seqs-per-backbone 1 --fgfr2-score-budget 2 --fgfr1-score-budget 1 --top-n 2`
