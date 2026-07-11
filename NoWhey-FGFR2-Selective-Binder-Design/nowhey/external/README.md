# External Tool Checkouts

The top-level setup stage clones or updates heavyweight external tools here when
network access is available:

- `RFdiffusion`
- `ProteinMPNN`
- `PeSTo`
- `PeSTo_Inference`
- `CARBonAra`
- `IPSAE`
- optional `BindCraft`
- optional `localcolabfold`

Large checkpoints are not committed. If automatic upstream downloads fail, the
pipeline writes exact placement instructions under `results/setup/`.

