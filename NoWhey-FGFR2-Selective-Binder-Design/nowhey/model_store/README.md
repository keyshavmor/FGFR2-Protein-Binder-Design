# Model Store

This folder is the local storage root for model checkpoints and databases used
by the NoWhey pipeline. It is intentionally separate from source code
and generated run results.

Expected layout:

```text
model_store/
|-- rfdiffusion/
|   `-- Complex_base_ckpt.pt
|-- proteinmpnn/
|   `-- soluble_model_weights/v_48_020.pt
|-- colabfold/
|   |-- params/
|   `-- databases/
|-- ipsae/
`-- boltz/
```

The launcher scripts do not download models automatically. Place official
weights/checkpoints here, or point the upstream tools at equivalent local paths.
Smoke tests use deterministic mock artifacts and do not require this folder to
contain real model files.

Observed local storage from the validated setup:

| Asset | Approximate size |
| --- | ---: |
| RFdiffusion `Complex_base_ckpt.pt` | 462 MB |
| ProteinMPNN soluble weights | 26 MB |
| ColabFold AF2 params | 3.5 GB |
