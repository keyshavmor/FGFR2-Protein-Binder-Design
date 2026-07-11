# 12-Hour Sprint Quickstart

Recommended sprint settings on a single 24 GB GPU:

```yaml
mode: sprint
num_backbones: 100-200
mpnn_sequences_per_backbone: 4
binder_length_range: [10, 50]
fgfr2_score_budget: 150-250
fgfr1_score_budget: 50-100
fgfr2_fast_num_models: 1
fgfr2_fast_num_recycles: 3
fgfr1_fast_num_models: 1
fgfr1_fast_num_recycles: 3
final_top_n: 50
final_rescore_num_models: 5
final_rescore_num_recycles: 12
```

Use 100 backbones if installation/setup is not already complete, 200 backbones
if environments and checkpoints are ready, and 300 only if RFdiffusion and
ColabFold are already known to run fast on this machine.

Start with:

```bash
bash run_nowhey_pipeline.sh --mode sprint --num-backbones 200 --mpnn-seqs-per-backbone 4 --fgfr2-score-budget 250 --fgfr1-score-budget 100 --clean-results
```
