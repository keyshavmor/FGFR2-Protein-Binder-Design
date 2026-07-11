# Environment Exceptions

CUDA/JAX/PyTorch tools often cannot share one Python environment. NoWhey keeps
stage environments under `envs/` and heavyweight repositories under `external/`.

If UV installation fails for ColabFold because of JAX/OpenMM constraints, install
LocalColabFold under `external/localcolabfold/` and expose `colabfold_batch` to
the runner.

RFdiffusion, ProteinMPNN, PeSTo, IPSAE, Boltz, and optional BindCraft remain
isolated. The user-facing entry point stays `run_nowhey_pipeline.sh`.

