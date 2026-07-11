# Build Notes — Differentiable Binder Hallucination Pipeline

Working directory: `/dss/dsshome1/0E/ge54max3/protein_design`
Created: 2026-05-09

This is a build log: what was scaffolded, why, and how to drive it. The pipeline targets the LRZ AI Systems Slurm cluster — Protenix runs on GPU partitions only.

## What was built

A from-scratch implementation of the three-strategy pipeline described in the spec:

1. **Strategy 1** — Differentiable binder hallucination via simplex-projected accelerated gradient descent over a per-position amino-acid PSSM, with spatially-weighted contact loss.
2. **Strategy 2** — Structure-informed reseeding via SolubleMPNN every 20 steps with calibrated temperature distribution.
3. **Trajectory-based early termination** — Logistic-regression classifier over scalar trajectory features at step 60, threshold-tuned for zero false negatives.

All heavy components are off-the-shelf and frozen:

| Component | What it is | Status |
|---|---|---|
| Protenix | Structure predictor (ByteDance), wrapped as a no-grad black-box evaluator | Real, GPU-verified (`adapters/protenix_real.py`); weights auto-downloaded on first call |
| SolubleMPNN | Inverse-folding oracle (ProteinMPNN family) | Real, vendored, weights loaded, GPU-verified |
| Logistic Regression classifier | Trajectory-based early termination | Real, sklearn |

The novelty is orchestration; nothing deep was trained.

Because Protenix's diffusion sampler has no practical autograd path, the
adapter argmaxes the binder PSSM, runs Protenix under `torch.no_grad`, and
returns detached tensors (real `(N, CA, C, O)` backbone via the per-atom
`atom_array` joined to `atom_to_token_idx`, plus per-token pLDDT and PAE,
and the scalar ipTM). The differentiable signal driving the PSSM optimizer
comes from the SolubleMPNN inverse-folding NLL term applied to that
detached backbone — ipTM/pLDDT/PAE/contact/ipSAE are per-step *metrics*
(treated as constants by autograd), so the gradient route is
PSSM → IF-NLL → backprop, and the structure predictor is the oracle that
re-anchors the trajectory at each reseeding step.

## Project layout

```
protein_design/
├── pyproject.toml              # uv-managed, Python 3.11
├── configs/
│   └── 2lgv.yaml               # example target spec (binder_length_range: [20, 50])
├── scripts/
│   └── smoke_gpu.sbatch        # Slurm GPU smoke test
├── src/protein_design/
│   ├── __init__.py
│   ├── constants.py            # AA20, AA19, cysteine masking
│   ├── contact_weights.py      # build per-residue weight tensor + cosine/heavy/fixed schedules
│   ├── orchestrator.py         # top-level Hallucinator + write_trajectory_table
│   ├── cli.py                  # pd-hallucinate, pd-train-classifier
│   ├── adapters/
│   │   ├── base.py             # StructurePredictor, InverseFoldingOracle ABCs
│   │   ├── protenix_real.py    # real Protenix wrapper (no-grad evaluator, real backbone)
│   │   └── soluble_mpnn_real.py # real ProteinMPNN forward, soluble weights
│   ├── io/
│   │   └── target.py           # YAML → TargetSpec, contact-weight expander
│   ├── loss/
│   │   ├── terms.py            # iptm, plddt, pae, contact, ipsae, ipfn (each isolated)
│   │   └── composite.py        # LossWeights + composite_loss
│   ├── optim/
│   │   ├── simplex.py          # closed-form simplex projection (Wang & Carreira-Perpiñán 2013)
│   │   ├── pssm.py             # PSSMState (uniform init, Cys masked, log sharpening, argmax)
│   │   ├── agd.py              # SimplexAGD — Nesterov accelerated GD with simplex projection
│   │   └── schedule.py         # ThreePhaseSchedule (100/50/15) + cosine_anneal
│   ├── reseeding/
│   │   ├── temperature.py      # calibrated T distribution {0.01:0.7, 0.1:0.15, 0.5:0.10, 1.0:0.05}
│   │   └── loop.py             # reseed_pssm_from_structure
│   └── classifier/
│       ├── features.py         # 13 scalar trajectory features
│       └── model.py            # train_classifier with FN-free threshold selection
├── tests/                      # 19 unit + integration tests
├── third_party/ProteinMPNN/    # cloned repo with soluble_model_weights/
└── outputs/                    # designs.fasta + trajectories.parquet per run
```

## How each strategy maps to code

### Strategy 1 — Differentiable hallucination

| Spec | Implementation |
|---|---|
| PSSM over 19 AAs (no Cys) | `PSSMState.uniform()` masks `CYS_IDX_IN_AA20` |
| Composite loss (ipTM, pLDDT, PAE, weighted contact, ipSAE, IF) | `loss/terms.py` and `loss/composite.py` |
| Simplex-projected AGD | `optim/simplex.py` (closed form) + `optim/agd.py` (Nesterov) |
| 3 phases: 100 soft / 50 log-sharpen / 15 refine | `ThreePhaseSchedule` defaults |
| 2LGV NMR template + zinc | `configs/2lgv.yaml` (consumed by RealProtenix when wired) |
| Per-residue contact weights (2 / 1 / 0) | `contact_weights.py` + `target.contact_weights` |
| Fixed / heavy(4×) / cosine(2→1) modes | `contact_scale_at()` |

### Strategy 2 — Structure-informed reseeding

| Spec | Implementation |
|---|---|
| Reseed every 20 steps (soft phase only) | `Hallucinator.run()` checks `cfg.reseed_every` |
| Inverse-fold via SolubleMPNN | `RealSolubleMPNN.logprobs(coords)` |
| Temperature-scaled soft PSSM | `PSSMState.from_logprobs(lp, T)` |
| T distribution {0.01:0.7, 0.1:0.15, 0.5:0.10, 1.0:0.05} | `reseeding/temperature.py` |

### Trajectory-based early termination

| Spec | Implementation |
|---|---|
| Snapshot at step 60 | `cfg.classifier_check_step = 60` |
| Features: ipTM, ipSAE, pLDDT, PAE, contacts | 13 in `TRAJECTORY_FEATURE_NAMES` |
| Logistic regression with FN-free threshold | `train_classifier(target_false_negative_rate=0.0)` |
| Inference hook in main loop | `Hallucinator.run()` calls `clf.should_terminate()` |

### ipSAE (Dunbrack 2024)

Added as a first-class metric and loss term:

$$\text{ipSAE} = \frac{1}{N_\text{iface}} \sum_{(i,j) \in \text{iface}} \frac{1}{1 + (\text{PAE}_{ij}/d_0)^2}$$

- Interface: CA–CA pairs under 10 Å.
- $d_0 = 1.24(L-15)^{1/3} - 1.8$ from TM-score formula, clamped at L ≥ 19.
- Soft variant (sigmoid mask) is differentiable for the loss; hard variant for logging.
- Default weight = 1.0 in `LossWeights`, equal to ipTM. Set `iptm=0.0` to use ipSAE alone.

## Decisions and constraints

### Symmetry-breaking init

`HallucinationConfig.init_noise = 0.02` adds Gaussian noise + simplex re-projection at init so multiple designs from the same target start at slightly different points. Safe to leave at 0 with real Protenix since its diffusion sampler is already stochastic per seed.

### Binder length cap

Per request, hard cap at 50 aa. CLI uses `IntRange(10, 50)` with default 50. Config range is `[20, 50]`. This is comfortably under Protenix's smallest cost bracket (500 tokens, ~17 s on A100), so each forward will be on the cheap end.

## How to run

Protenix needs CUDA — submit via Slurm. The login node can edit code and run SolubleMPNN-only tests on CPU, but a real `pd-hallucinate` invocation must run inside a GPU job.

```bash
# Inside a GPU sbatch script (e.g. extend scripts/smoke_gpu.sbatch):
source /dss/dsshome1/0E/ge54max3/protein_design/.venv/bin/activate

# 4 designs against 2LGV
pd-hallucinate \
  --target configs/2lgv.yaml \
  --protenix-weights /path/to/protenix_mini_default_v0.5.0.pt \
  --n-designs 4 \
  --binder-length 50 \
  --out outputs/run \
  --seed 42

# Train the early-termination classifier from harvested trajectories
pd-train-classifier \
  --trajectories outputs/run/trajectories.parquet \
  --out outputs/classifier.joblib \
  --success-iptm 0.7

# Apply it on a future run
pd-hallucinate ... --classifier outputs/classifier.joblib
```

From Python:

```python
from protein_design.io.target import load_target
from protein_design.adapters.protenix_real import RealProtenix
from protein_design.adapters.soluble_mpnn_real import RealSolubleMPNN
from protein_design.orchestrator import HallucinationConfig, Hallucinator

target = load_target("configs/2lgv.yaml")
predictor = RealProtenix(weights_path="/path/to/protenix_weights.pt", device="cuda")
oracle    = RealSolubleMPNN(device="cuda")
cfg = HallucinationConfig(binder_length=50, seed=42)
h = Hallucinator(predictor, oracle, target, cfg)
rec = h.run(design_id=0)
print(rec.final_sequence, rec.final_iptm)
```

Output artifacts:
- `outputs/<run>/designs.fasta` — argmax sequences with `iptm` and `loss` headers.
- `outputs/<run>/trajectories.parquet` — step-by-step features for classifier training.

## Tests

19 tests, all passing in ~2 s on CPU:

- `test_simplex.py` — projection sums to 1, mask zeroes excluded dim, batch shapes.
- `test_pssm.py` — uniform init excludes Cys, log sharpening concentrates probability.
- `test_contact_weights.py` — schedules return correct values.
- `test_target_loader.py` — YAML expansion, length mismatch raises.
- `test_real_soluble_mpnn.py` — real MPNN shape, normalization, determinism (auto-skipped if repo absent).
- `test_ipsae.py` — range, PAE-monotonicity, zero-when-no-interface, gradient flow, TM-d0 clamps.

## What still needs runtime data (not stubs)

- **Classifier needs real training data.** The logistic-regression model in
  `classifier/model.py` is real; what it needs is harvested trajectories.
  Run a few hundred designs end-to-end, then fit on
  `outputs/<run>/trajectories.parquet`. Until then, leaving
  `classifier=None` on the `Hallucinator` skips early termination cleanly.
- **Protenix template / MSA features.** The adapter passes
  `use_template=False, use_msa=False` for the binder side (MSAs do not
  exist for hallucinated sequences, by design). The 2LGV PDB is bundled
  at `data/templates/2lgv.pdb` for reference / future template use; it is
  not currently injected into the Protenix sample dict.

## Cost projection for real Protenix (from the project doc)

For an 80-aa target + 50-aa binder (~130 residues, well under 500 tokens):

- Forward: ~5–17 s on A100.
- Backward: ~2× forward.
- 165 hallucination steps: ~30 min per design.
- 8 designs: ~4 GPU-hours.
- Use `protenix_mini_default_v0.5.0` for hallucination loops; only crank `protenix_base_default_v1.0.0` and `sample_diffusion.N_step` for final validation.
- Drop `--use_msa false` for the binder (no MSA exists for hallucinated sequences); keep MSA + template enabled for the target.
