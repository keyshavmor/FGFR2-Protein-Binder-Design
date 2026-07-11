# CODEX MASTER PROMPT — nowhey FGFR2/FGFR1 Selective Binder Pipeline v3

You are Codex operating as a senior computational protein-design engineer and reproducibility-focused ML infrastructure engineer.

Build or update the project codebase in the folder:

```text
/home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/nowhey
```

The receptor files are located here:

```text
/home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors
```

The target receptor is:

```text
/home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors/1DJS.pdb
```

Interpret this as the **FGFR2 target receptor**.

The receptor we want to avoid binding is:

```text
/home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors/1EVT.pdb
```

Interpret this as the **FGFR1 negative counter-screen receptor**.

The initial manually identified FGFR2 hotspot residues from 1DJS are:

```text
A:ALA284
A:LEU166
A:VAL169
```

The pipeline must first **identify and validate high-probability selective binding sites** on FGFR2 versus FGFR1, and only then proceed to de novo binder generation.

This is a hackathon pipeline with a 12-hour submission target on a single 24 GB GPU. It must be automated end-to-end, logged, resumable, and able to produce a top-50 candidate submission packet.

---

## 0. Critical interpretation and scoring direction

Do **not** invert PAE.

For the desired **FGFR2–binder** complex:

```text
FGFR2 ipSAE: as close to 1.0 as possible.
FGFR2 interface PAE: much lower than 5 Å; elite median interface PAE <= 3 Å.
FGFR2 hotspot contact count: very high.
FGFR2 total surface/interface contact count: high.
A166 / A169 / A284 should be directly contacted if geometrically possible.
```

For the undesired **FGFR1–binder** complex:

```text
FGFR1 ipSAE: very low, ideally <= 0.20.
FGFR1 interface PAE: > 5 Å, preferably > 8 Å, OR no confident interface detected.
FGFR1 contact count: negligible, ideally 0–3 heavy-atom contacts.
```

Important:

```text
Low FGFR1 interface PAE is BAD if the binder also makes many contacts to FGFR1.
That means AlphaFold/ColabFold confidently predicts an off-target interface.
```

Acceptable FGFR1 behavior is:

```text
low FGFR1 ipSAE
+ negligible FGFR1 contacts
+ FGFR1 interface PAE > 5 Å / > 8 Å
OR no detectable FGFR1 interface
```

---

## 1. Scientific design philosophy

Implement a wet-lab-realistic competition-grade funnel:

```text
1. Analyze existing nowhey codebase and package imports.
2. Create UV environment TOML files for each pipeline stage.
3. Clear previous generated results safely from nowhey/results, nowhey/work, nowhey/logs.
4. Prepare FGFR2 and FGFR1 receptor structures.
5. Identify selective FGFR2 binding patches before design.
6. Generate hotspot-guided de novo binder backbones.
7. Sequence-design binders.
8. Score FGFR2 binding with AF2/ColabFold + ipSAE + PAE + contact counts.
9. Counter-screen against FGFR1.
10. Optional cross-check with Boltz-2 / BindCraft / CARBonAra.
11. Rank and export top-50 candidates.
12. Generate human-readable reports, FASTA, PDBs, CSVs, JSON logs, and PyMOL visualization scripts.
```

The method should be biologically realistic and wet-lab-replicable. Do **not** produce only pretty predicted complexes. Produce candidates that could plausibly be synthesized, expressed, purified, and tested by BLI/SPR.

Use the design logic of successful modern binder-design workflows:

```text
Generate many candidates.
Use multiple independent filters.
Reject confident off-targets.
Export orderable sequences.
Do not claim success without wet-lab validation.
```

---

## 2. Preferred method and model stack

Use this stack as the main route:

```text
PeSTo / geometric receptor analysis
→ selective hotspot discovery
→ RFdiffusion hotspot-guided backbone generation
→ ProteinMPNN sequence design
→ optional CARBonAra sequence diversity
→ ColabFold / AF2-Multimer scoring
→ official ipSAE scoring
→ FGFR1 counter-screening
→ optional Boltz-2 cross-check
→ optional BindCraft cropped-target rescue
→ top-50 wet-lab packet
```

### Why these models

1. **RFdiffusion** is the primary backbone generator because it supports conditional structure generation and binder design, including hotspot-guided PPI design.
2. **ProteinMPNN** is the primary sequence designer because it is fast, robust, and commonly used after backbone generation. Prefer soluble weights for wet-lab expression.
3. **PeSTo** is used for interface-probability sanity checking and selective hotspot discovery, not as the generator.
4. **CARBonAra** is optional for sequence diversification, especially if the local structural context matters.
5. **ColabFold / AlphaFold2-Multimer v3** is the practical scoring engine because it outputs structures, PAE, pLDDT, pTM/ipTM-like metrics, and is batchable.
6. **ipSAE** is the main interface-confidence score because the project explicitly optimizes ipSAE and PAE-based interface quality.
7. **Boltz-2** is optional as an independent cross-check for final candidates, not the primary ranker.
8. **BindCraft** is optional because it has strong wet-lab evidence, but can be GPU-heavy. On 24 GB VRAM, use it only on cropped FGFR2 targets and only as a parallel/rescue route.

Do not use AlphaFold 3 as the core local tool because it may require access to Google model parameters and is not appropriate for a 12-hour fully automated local hackathon pipeline unless the user already has keys/weights installed.

---

## 3. Hardware and runtime assumptions

Assume:

```text
GPU VRAM: 24 GB
Execution: sequential, one active stage at a time
OS: Linux
Shell: bash
Package manager: uv
Python: 3.10 or 3.11 depending on stage
```

The pipeline must run sequentially. Never run RFdiffusion, ColabFold, BindCraft, and Boltz simultaneously.

Design for 24 GB VRAM by:

```text
- using cropped receptor structures for generation;
- keeping binder length around 50–90 aa;
- using batch size 1 for AF2/ColabFold;
- using fast triage settings first;
- final high-recycle scoring only on finalists;
- negative-screening FGFR1 only on top FGFR2 candidates, not every raw sequence unless mode=production.
```

---

## 4. One top script to rule all scripts

Create this executable script:

```text
run_nowhey_pipeline.sh
```

It must run the full pipeline end-to-end without manual script starts.

Example usage:

```bash
bash run_nowhey_pipeline.sh \
  --root /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/nowhey \
  --receptors /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  --mode sprint \
  --num-backbones 200 \
  --mpnn-seqs-per-backbone 4 \
  --fgfr2-score-budget 250 \
  --fgfr1-score-budget 100 \
  --clean-results
```

The script must:

1. verify it is operating inside the expected `nowhey` root;
2. verify `uv`, `git`, `wget`/`curl`, `nvidia-smi`, and `python` exist;
3. create UV environments for each stage if missing;
4. deactivate the previous environment before activating the next;
5. activate the correct stage environment;
6. run each stage in order;
7. log every stage to `logs/stages/`;
8. log every design to `logs/designs/<design_id>.jsonl`;
9. fail fast on dangerous missing inputs;
10. resume if outputs already exist unless `--clean-results` is set;
11. produce a final top-50 packet.

### Environment switching requirement

Implement shell functions like:

```bash
deactivate_current_env() {
  if [[ -n "${VIRTUAL_ENV:-}" ]]; then
    deactivate || true
  fi
}

activate_uv_env() {
  local env_name="$1"
  deactivate_current_env
  source "${NOWHEY_ROOT}/envs/${env_name}/.venv/bin/activate"
  echo "[ENV] Activated ${env_name}: ${VIRTUAL_ENV}"
}
```

Use `uv venv` and `uv pip install` to create/populate each environment.

Where a tool cannot realistically be installed in a pure UV environment due to upstream CUDA/JAX/conda constraints, do this:

```text
- keep the stage isolated under nowhey/external/<tool>/;
- wrap the tool in run scripts called by the top script;
- record this exception in docs/ENVIRONMENT_EXCEPTIONS.md;
- do not require manual activation by the user.
```

The user still gets a single top-level command.

---

## 5. Safe cleanup of old results

If `--clean-results` is passed, clear generated results from:

```text
nowhey/results/
nowhey/work/
nowhey/logs/
```

Safety requirements:

```text
- Never run rm -rf on /, /home, /home/mandalorian, or the project parent.
- Resolve absolute paths with realpath.
- Confirm every deletion target starts with ${NOWHEY_ROOT}/.
- Create the directories again after deletion.
- Write cleanup log to logs/cleanup_<timestamp>.log.
```

Do not delete:

```text
nowhey/external/
nowhey/envs/
nowhey/configs/
nowhey/data/
nowhey/docs/
nowhey/scripts/
```

unless the user passes an explicit `--reset-installation` flag.

---

## 6. Analyze current nowhey packages and create UV TOML environments

Before writing install logic, inspect the existing nowhey codebase.

Create:

```text
scripts/00_analyze_codebase_deps.py
```

It must:

1. recursively scan `nowhey/**/*.py`;
2. parse imports using Python AST;
3. ignore standard-library imports;
4. group imports by likely pipeline stage;
5. inspect existing `requirements.txt`, `pyproject.toml`, `environment.yml`, and shell scripts if present;
6. inspect cloned external repo requirement files after cloning;
7. write a dependency report.

Outputs:

```text
results/setup/import_inventory.csv
results/setup/import_inventory.json
results/setup/dependency_report.md
uv_environments.toml
```

Create this TOML file:

```text
uv_environments.toml
```

It should define separate environments/stages:

```toml
[env.orchestrator]
python = "3.11"
path = "envs/orchestrator"
purpose = "pipeline orchestration, PDB parsing, metrics, reports"
dependencies = [
  "biopython>=1.84",
  "numpy>=1.26",
  "scipy>=1.11",
  "pandas>=2.2",
  "pyyaml>=6.0",
  "typer>=0.12",
  "rich>=13.7",
  "loguru>=0.7",
  "tqdm>=4.66",
  "networkx>=3.2",
  "matplotlib>=3.8",
  "openpyxl>=3.1",
  "gemmi>=0.6",
  "biotite>=0.41"
]

[env.pesto]
python = "3.10"
path = "envs/pesto"
purpose = "PeSTo interface probability inference"
dependencies = [
  "numpy",
  "scipy",
  "pandas",
  "biopython",
  "torch",
  "torchvision"
]

[env.rfdiffusion]
python = "3.10"
path = "envs/rfdiffusion"
purpose = "RFdiffusion hotspot-guided binder backbone generation"
dependencies = [
  "numpy<2",
  "scipy",
  "pandas",
  "biopython",
  "torch",
  "dgl",
  "hydra-core",
  "omegaconf",
  "e3nn"
]

[env.proteinmpnn]
python = "3.10"
path = "envs/proteinmpnn"
purpose = "ProteinMPNN inverse-folding sequence design"
dependencies = [
  "numpy",
  "scipy",
  "biopython",
  "torch",
  "tqdm"
]

[env.colabfold]
python = "3.11"
path = "envs/colabfold"
purpose = "ColabFold/AF2-Multimer complex prediction"
dependencies = [
  "colabfold[alphafold]",
  "jax[cuda12]",
  "openmm"
]

[env.ipsae]
python = "3.11"
path = "envs/ipsae"
purpose = "official ipSAE and fallback interface scoring"
dependencies = [
  "numpy",
  "pandas",
  "biopython"
]

[env.boltz]
python = "3.11"
path = "envs/boltz"
purpose = "optional Boltz-2 independent cross-check"
dependencies = [
  "boltz[cuda]"
]

[env.reports]
python = "3.11"
path = "envs/reports"
purpose = "top-50 packet, FASTA, PyMOL scripts, summaries"
dependencies = [
  "pandas",
  "numpy",
  "biopython",
  "openpyxl",
  "jinja2",
  "pyyaml"
]
```

Also create individual stage pyprojects:

```text
envs/orchestrator/pyproject.toml
envs/pesto/pyproject.toml
envs/rfdiffusion/pyproject.toml
envs/proteinmpnn/pyproject.toml
envs/colabfold/pyproject.toml
envs/ipsae/pyproject.toml
envs/boltz/pyproject.toml
envs/reports/pyproject.toml
```

The top script should generate these if they do not exist.

Important: CUDA/PyTorch installation can be system-specific. Use the latest stable CUDA-compatible PyTorch recommended for the detected driver. If automatic detection fails, print a clear message and use the CUDA 12.x PyTorch index by default.

---

## 7. External model repositories and checkpoint handling

Create:

```text
scripts/01_setup_external_tools.sh
scripts/01_setup_external_tools.py
```

The setup must clone/update external tools under:

```text
external/
```

### 7.1 RFdiffusion

Clone:

```bash
git clone https://github.com/RosettaCommons/RFdiffusion external/RFdiffusion
```

Use official RFdiffusion checkpoints. Prefer the official complex/binder checkpoint if present in the upstream release. Do not invent checkpoint URLs. Use the upstream README/download instructions.

Expected checkpoint priority:

```text
1. Complex_base_ckpt.pt or equivalent official complex/binder checkpoint
2. Complex_Fold_base_ckpt.pt or equivalent if upstream recommends it
3. Base_ckpt.pt only as fallback
```

Write code that checks:

```text
external/RFdiffusion/models/
```

If no checkpoint exists, the setup script should attempt official documented downloads if available. If automatic download fails, write:

```text
results/setup/MISSING_CHECKPOINTS.md
```

with exact instructions.

RFdiffusion command must support:

```text
ppi.hotspot_res=[A166,A169,A284]
```

and later dynamically discovered hotspot sets.

### 7.2 ProteinMPNN

Clone:

```bash
git clone https://github.com/dauparas/ProteinMPNN external/ProteinMPNN
```

Use:

```text
Primary: soluble_model_weights/v_48_020.pt
Secondary: vanilla_model_weights/v_48_020.pt
Optional diversity: vanilla_model_weights/v_48_030.pt if present
```

Use soluble weights as primary because final binders should be wet-lab-expressible.

### 7.3 PeSTo / PeSTo inference

Clone:

```bash
git clone https://github.com/LBM-EPFL/PeSTo external/PeSTo
git clone https://github.com/LBM-EPFL/PeSTo_Inference external/PeSTo_Inference
```

Use PeSTo to generate per-residue interface probabilities for:

```text
FGFR2 1DJS
FGFR1 1EVT
cropped FGFR2 patches
cropped FGFR1 mapped patches
```

If PeSTo inference is not locally functional, the pipeline should still proceed with geometric/contact/RSA analysis and write:

```text
results/setup/PESTO_NOT_AVAILABLE.md
```

### 7.4 CARBonAra

Clone:

```bash
git clone https://github.com/LBM-EPFL/CARBonAra external/CARBonAra
```

Use it only optionally for sequence diversification after RFdiffusion backbones.

### 7.5 ColabFold / AF2-Multimer

Preferred:

```text
Use LocalColabFold or pip/uv-installed ColabFold, whichever works reliably on the user's CUDA/JAX stack.
```

Try UV first. If UV install fails due to JAX/OpenMM conflicts, install LocalColabFold under:

```text
external/localcolabfold/
```

and wrap its binary from the top script.

Use:

```bash
colabfold_batch --model-type alphafold2_multimer_v3
```

Use `--num-recycle 3` and `--num-models 1` for fast triage. Use higher settings only for finalists.

### 7.6 IPSAE

Clone/download:

```bash
git clone https://github.com/DunbrackLab/IPSAE external/IPSAE
```

Run official:

```bash
python external/IPSAE/ipsae.py <af2_json> <af2_pdb> <pae_cutoff> <dist_cutoff>
```

If official ipSAE fails, compute fallback metrics but never label fallback as official.

Columns must be explicit:

```text
fgfr2_ipsae_official
fgfr2_ipsae_fallback
fgfr1_ipsae_official
fgfr1_ipsae_fallback
```

### 7.7 Boltz-2 optional cross-check

Install in its own UV environment:

```bash
uv pip install -U "boltz[cuda]"
```

Run only on top candidates, not the full candidate set.

### 7.8 BindCraft optional route

Clone:

```bash
git clone https://github.com/martinpacesa/BindCraft external/BindCraft
```

Use only as optional/rescue/parallel route with cropped FGFR2 target and short binders.

BindCraft must not be required for the end-to-end run because installation can be heavier and may have PyRosetta/licensing constraints.

---

## 8. Repository layout to create/update

Create/update this structure in `nowhey`:

```text
nowhey/
  README.md
  QUICKSTART_12_HOUR_SPRINT.md
  run_nowhey_pipeline.sh
  uv_environments.toml
  configs/
    project.yaml
    receptors.yaml
    selective_hotspot_discovery.yaml
    rfdiffusion.yaml
    proteinmpnn.yaml
    colabfold.yaml
    ipsae.yaml
    thresholds.yaml
    runtime_profiles.yaml
  docs/
    PIPELINE_STAGES.md
    OPTIMIZATION_CRITERIA.md
    TOOLCHAIN_RATIONALE.md
    ENVIRONMENT_EXCEPTIONS.md
    RUNTIME_ESTIMATES.md
    WETLAB_VALIDATION_PLAN.md
  data/
    receptors/
    prepared/
    fastas/
  scripts/
    00_analyze_codebase_deps.py
    01_setup_external_tools.sh
    01_setup_external_tools.py
    02_prepare_receptors.py
    03_align_fgfr2_fgfr1.py
    04_discover_selective_hotspots.py
    05_make_pymol_hotspot_scripts.py
    06_make_rfdiffusion_commands.py
    07_run_rfdiffusion_stage.py
    08_run_proteinmpnn_stage.py
    09_optional_run_carbonara_stage.py
    10_prefilter_backbones_and_sequences.py
    11_make_colabfold_fastas.py
    12_run_colabfold_stage.py
    13_parse_colabfold_outputs.py
    14_compute_interface_metrics.py
    15_compute_ipsae_wrapper.py
    16_fgfr1_counter_screen.py
    17_rank_designs.py
    18_optional_boltz_crosscheck.py
    19_make_top50_packet.py
    20_make_final_report.py
  external/
    README.md
  envs/
    orchestrator/
    pesto/
    rfdiffusion/
    proteinmpnn/
    colabfold/
    ipsae/
    boltz/
    reports/
  results/
    setup/
    prepared/
    hotspot_discovery/
    rfdiffusion_backbones/
    mpnn_sequences/
    carbonara_sequences/
    prefilter/
    colabfold_fgfr2/
    colabfold_fgfr1/
    boltz/
    metrics/
    ranked/
    wetlab_packet/
  logs/
    stages/
    designs/
    commands/
  work/
```

---

## 9. Receptor preparation

Implement:

```text
scripts/02_prepare_receptors.py
```

Inputs:

```text
--receptors-dir /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors
--fgfr2-pdb 1DJS.pdb
--fgfr1-pdb 1EVT.pdb
```

Tasks:

1. Load 1DJS.pdb.
2. Identify FGFR2 receptor chain. Prefer chain A if present and protein-like.
3. Identify FGF/ligand chain(s) if present, only for footprint calculation.
4. Load 1EVT.pdb.
5. Identify FGFR1 receptor chain(s). Use protein-chain length and known receptor-domain position if multiple chains exist.
6. Remove waters, ions, and non-protein molecules for receptor-only design.
7. Preserve original residue numbering.
8. Save cleaned structures.

Outputs:

```text
results/prepared/fgfr2_1djs_receptor_clean.pdb
results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb
results/prepared/fgfr2_1djs_full_clean.pdb
results/prepared/fgfr1_1evt_receptor_clean.pdb
results/prepared/fgfr1_1evt_full_clean.pdb
results/prepared/receptor_preparation_report.json
results/prepared/receptor_preparation_report.md
```

Hotspot existence check:

```text
Verify chain A residues 166, 169, 284 exist and residue names are LEU, VAL, ALA respectively.
If residue names differ, abort and print exact detected residues.
```

---

## 10. FGFR2-vs-FGFR1 structural alignment

Implement:

```text
scripts/03_align_fgfr2_fgfr1.py
```

Purpose:

```text
Map FGFR2 residues to structurally equivalent FGFR1 residues so we can penalize FGFR2 patches that are structurally/chemically similar in FGFR1.
```

Methods:

1. Try PyMOL `align` if pymol is installed.
2. Try TM-align if available in PATH.
3. Fallback to Bio.PDB sequence/structure superposition.

Outputs:

```text
results/hotspot_discovery/fgfr2_to_fgfr1_residue_map.csv
results/hotspot_discovery/fgfr2_fgfr1_alignment_report.md
results/hotspot_discovery/fgfr2_fgfr1_aligned.pdb
```

The mapping CSV should contain:

```text
fgfr2_chain
fgfr2_resi
fgfr2_resn
fgfr1_chain
fgfr1_resi
fgfr1_resn
ca_distance_after_alignment
same_residue_name
similar_residue_class
```

---

## 11. Selective hotspot discovery before binder design

Implement:

```text
scripts/04_discover_selective_hotspots.py
```

This is mandatory and must run before RFdiffusion.

### 11.1 Per-residue features to compute

For each FGFR2 residue and mapped FGFR1 residue:

```text
residue name
residue number
chain
solvent accessibility / approximate RSA
PeSTo protein-interface probability if available
distance to manually specified hotspots A166/A169/A284
distance to FGF1 footprint in 1DJS if ligand chain exists
whether residue contacts FGF1 in 1DJS
whether structurally equivalent FGFR1 residue contacts FGF1 in 1EVT
residue conservation class
chemical similarity between FGFR2 residue and mapped FGFR1 residue
local patch score within 8 Å / 10 Å / 12 Å
```

Use freesasa if available. If freesasa is unavailable, estimate exposure with neighbor counts and write a warning.

### 11.2 FGF footprint calculation

If 1DJS contains FGF chain(s), compute FGFR2 receptor residues within 4.0 Å and 6.0 Å of FGF.

If 1EVT contains FGF chain(s), compute FGFR1 receptor residues within 4.0 Å and 6.0 Å of FGF.

Outputs:

```text
results/hotspot_discovery/fgfr2_fgf_footprint.csv
results/hotspot_discovery/fgfr1_fgf_footprint.csv
```

The binder should block the FGFR2 footprint while avoiding FGFR1-like footprint residues.

### 11.3 SelectiveHotspotScore

For every FGFR2 residue, compute:

```python
selective_hotspot_score =
    0.30 * fgfr2_pesto_interface_probability
  + 0.20 * fgfr2_surface_exposure_score
  + 0.20 * fgfr2_fgf_footprint_score
  + 0.15 * proximity_to_manual_hotspots_score
  + 0.15 * local_patch_coherence_score
  - 0.30 * mapped_fgfr1_pesto_interface_probability
  - 0.25 * mapped_fgfr1_fgf_footprint_score
  - 0.20 * fgfr1_chemical_similarity_penalty
```

If PeSTo is unavailable, redistribute the PeSTo weights across exposure, FGF footprint, and local patch coherence. Record that in the report.

### 11.4 Candidate selective patches

Cluster high-scoring residues into patches using spatial proximity.

Candidate patch criteria:

```text
At least one of A166/A169/A284 is included or within 8 Å.
Prefer patches that include at least two of A166/A169/A284.
Prefer patches overlapping the FGF1 footprint on FGFR2.
Reject patches whose mapped FGFR1 residues have high interface probability or high FGF-contact overlap.
Reject patches that are buried and inaccessible.
```

Outputs:

```text
results/hotspot_discovery/fgfr2_selective_residue_scores.csv
results/hotspot_discovery/fgfr2_selective_patches.csv
results/hotspot_discovery/recommended_hotspots.yaml
results/hotspot_discovery/recommended_hotspots.json
results/hotspot_discovery/hotspot_discovery_report.md
configs/rfdiffusion_hotspots_from_discovery.yaml
```

The default RFdiffusion hotspots should be:

```text
A166,A169,A284
```

But the pipeline should also create an optional expanded hotspot list from discovered selective patches:

```text
A166,A169,A284,<top additional residues from the same selective patch>
```

Do not add more than 6 hotspots for RFdiffusion. RFdiffusion generally works better with a concise hotspot set.

---

## 12. PyMOL visualization scripts

Implement:

```text
scripts/05_make_pymol_hotspot_scripts.py
```

Create:

```text
results/hotspot_discovery/view_fgfr2_hotspots.pml
results/hotspot_discovery/view_fgfr2_vs_fgfr1_alignment.pml
results/wetlab_packet/view_top50_candidates.pml
```

The hotspot visualization script should:

```pymol
load results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb, FGFR2
hide everything
show cartoon, FGFR2
show surface, FGFR2
set transparency, 0.45, FGFR2
color slate, FGFR2

select manual_hotspots, chain A and resi 166+169+284
show sticks, manual_hotspots
color magenta, manual_hotspots
label manual_hotspots and name CA, "%s%s" % (resn,resi)

# If discovered hotspots exist:
# select discovered_hotspots, chain A and resi <list>
# show sticks, discovered_hotspots
# color cyan, discovered_hotspots

zoom manual_hotspots, 15
```

For top candidates, create one PyMOL file per top design and one combined script:

```text
results/wetlab_packet/pymol/top_001.pml
...
results/wetlab_packet/pymol/view_all_top50.pml
```

---

## 13. RFdiffusion generation

Implement:

```text
scripts/06_make_rfdiffusion_commands.py
scripts/07_run_rfdiffusion_stage.py
```

Input hotspot YAML:

```text
configs/rfdiffusion_hotspots_from_discovery.yaml
```

Default hotspot set:

```text
ppi.hotspot_res=[A166,A169,A284]
```

Dynamic discovered set example:

```text
ppi.hotspot_res=[A166,A169,A284,Axxx,Ayyy]
```

Do not use more than 6 hotspots.

### Binder length modes

Because A166/A169/A284 are spatially broad, default to:

```text
binder_length_min: 55
binder_length_max: 90
```

Also implement strict 50-aa mode:

```text
binder_length_min: 45
binder_length_max: 60
```

### RFdiffusion command template

Generate commands similar to:

```bash
python external/RFdiffusion/scripts/run_inference.py \
  inference.input_pdb=results/prepared/fgfr2_1djs_hotspot_crop_24A.pdb \
  inference.output_prefix=results/rfdiffusion_backbones/fgfr2_hotspot \
  inference.num_designs=${NUM_BACKBONES} \
  'contigmap.contigs=[A<start>-<end>/0 55-90]' \
  'ppi.hotspot_res=[A166,A169,A284]' \
  denoiser.noise_scale_ca=0.5 \
  denoiser.noise_scale_frame=0.5
```

The script must automatically choose `<start>-<end>` based on the cropped target residue range.

After RFdiffusion, run a geometry prefilter:

```text
Reject backbones whose binder is not within 6 Å of at least 2/3 manual hotspots.
Rank backbones higher if they contact all 3 hotspots.
```

Outputs:

```text
results/rfdiffusion_backbones/*.pdb
results/prefilter/backbone_geometry_scores.csv
```

---

## 14. ProteinMPNN sequence design

Implement:

```text
scripts/08_run_proteinmpnn_stage.py
```

Design only the binder chain. Keep FGFR2 fixed.

Use ProteinMPNN soluble weights first:

```text
soluble_model_weights/v_48_020.pt
```

Generate:

```text
sprint mode: 4 sequences per backbone
standard mode: 8 sequences per backbone
production mode: 8–16 sequences per backbone
```

Sampling temperatures:

```text
0.1 0.2 0.3
```

Basic wet-lab filters before AF2 scoring:

```text
45 <= binder length <= 90
no unpaired cysteine unless explicitly designed
no hydrophobic run > 5
net charge roughly between -8 and +8 for 50–90 aa binders
reject obvious aggregation-prone sequences
reject sequences with too many glycines/prolines in secondary-structure cores if detectable
```

Outputs:

```text
results/mpnn_sequences/all_mpnn_sequences.fasta
results/mpnn_sequences/mpnn_sequence_scores.csv
results/prefilter/sequence_prefilter_scores.csv
```

---

## 15. Optional CARBonAra sequence diversification

Implement:

```text
scripts/09_optional_run_carbonara_stage.py
```

Run only on top RFdiffusion backbones after geometry filtering.

Outputs:

```text
results/carbonara_sequences/carbonara_sequences.fasta
results/carbonara_sequences/carbonara_sequence_scores.csv
```

Do not make CARBonAra mandatory.

---

## 16. Candidate prefilter before expensive AF2/ColabFold

Implement:

```text
scripts/10_prefilter_backbones_and_sequences.py
```

Purpose:

```text
Reduce thousands of generated designs to a scoring budget that can fit into 12 hours.
```

Inputs:

```text
results/prefilter/backbone_geometry_scores.csv
results/prefilter/sequence_prefilter_scores.csv
```

Scoring budget parameters:

```text
--fgfr2-score-budget
--fgfr1-score-budget
--mode sprint/standard/production
```

Default sprint settings:

```text
num_backbones: 100-200
mpnn_seqs_per_backbone: 4
fgfr2_score_budget: 150-250
fgfr1_score_budget: 50-100
final_rescore_budget: 50
```

Output:

```text
results/prefilter/candidates_for_fgfr2_colabfold.csv
results/prefilter/candidates_for_fgfr2_colabfold.fasta
```

---

## 17. ColabFold / AF2-Multimer positive FGFR2 screen

Implement:

```text
scripts/11_make_colabfold_fastas.py
scripts/12_run_colabfold_stage.py
scripts/13_parse_colabfold_outputs.py
```

Use paired FASTA format:

```fasta
>design_id_fgfr2
FGFR2_TARGET_SEQUENCE:BINDER_SEQUENCE
```

Fast triage settings:

```text
model_type: alphafold2_multimer_v3
num_models: 1
num_recycles: 3
num_seeds: 1
templates: false by default
batch_size: 1
```

Final rescore settings for top candidates:

```text
model_type: alphafold2_multimer_v3
num_models: 5
num_recycles: 12
num_seeds: 3
templates: false unless explicitly testing template-assisted confidence
batch_size: 1
```

Important:

```text
Cache the FGFR2 target sequence/MSA if possible.
Do not rerun target MSAs unnecessarily.
Do not run relaxation during broad triage.
Only optionally relax top final candidates.
```

Outputs:

```text
results/colabfold_fgfr2/
results/metrics/fgfr2_colabfold_parse.csv
```

---

## 18. Interface metrics and ipSAE

Implement:

```text
scripts/14_compute_interface_metrics.py
scripts/15_compute_ipsae_wrapper.py
```

For every predicted FGFR2 complex compute:

```text
fgfr2_ipsae_official
fgfr2_ipsae_fallback
fgfr2_interface_pae_median
fgfr2_interface_pae_p10
fgfr2_interface_pae_p90
fgfr2_hotspot_total_heavy_atom_contacts
fgfr2_hotspot_166_contacts
fgfr2_hotspot_169_contacts
fgfr2_hotspot_284_contacts
fgfr2_unique_binder_residues_contacting_hotspots
fgfr2_all_3_hotspots_contacted
fgfr2_at_least_2_hotspots_contacted
fgfr2_total_interface_heavy_atom_contacts
fgfr2_interface_residue_count
fgfr2_binder_plddt_mean
fgfr2_interface_plddt_mean
fgfr2_clash_count
fgfr2_fgf_footprint_overlap_count
```

Contact definition:

```text
heavy-atom pair distance <= 4.0 Å
```

Hotspot contact definition:

```text
heavy-atom contacts where target residue is A166, A169, or A284
```

Interface PAE definition:

```text
Use target residues and binder residues that are in interface contact.
Extract both target→binder and binder→target PAE if asymmetric.
Report median, p10, p90.
```

If no contacts exist:

```text
interface_pae_median = null
contact_count = 0
ipsae may be null/low
```

Outputs:

```text
results/metrics/fgfr2_interface_metrics.csv
results/metrics/fgfr2_ipsae_scores.csv
```

---

## 19. FGFR1 negative counter-screen

Implement:

```text
scripts/16_fgfr1_counter_screen.py
```

Select candidates for FGFR1 counter-screen:

```text
Top candidates by FGFR2 ipSAE, low FGFR2 PAE, and high hotspot contacts.
Default sprint: top 50–100.
```

Create paired FASTA:

```fasta
>design_id_fgfr1
FGFR1_COUNTERSCREEN_SEQUENCE:BINDER_SEQUENCE
```

Run ColabFold/AF2-Multimer with fast negative-screen settings first:

```text
model_type: alphafold2_multimer_v3
num_models: 1
num_recycles: 3
num_seeds: 1
templates: false
batch_size: 1
```

For candidates that pass FGFR1 screen and are in top 50, optional final FGFR1 rescore:

```text
num_models: 5
num_recycles: 12
num_seeds: 3
```

Compute:

```text
fgfr1_ipsae_official
fgfr1_ipsae_fallback
fgfr1_interface_pae_median
fgfr1_interface_pae_p90
fgfr1_total_interface_heavy_atom_contacts
fgfr1_unique_binder_residue_contacts
fgfr1_confident_offtarget_flag
fgfr1_mapped_hotspot_like_contacts
```

Reject confident off-targets.

Off-target rejection logic:

```python
reject = False

if fgfr1_ipsae_official is not None and fgfr1_ipsae_official >= 0.35:
    reject = True

if fgfr1_total_interface_heavy_atom_contacts >= 8:
    if fgfr1_interface_pae_median is not None and fgfr1_interface_pae_median <= 5.0:
        reject = True

if fgfr1_total_interface_heavy_atom_contacts >= 20:
    reject = True

# Acceptable negative behavior:
# fgfr1_ipsae <= 0.20
# fgfr1 contacts <= 3
# fgfr1 PAE > 5 or > 8, or no interface
```

Outputs:

```text
results/metrics/fgfr1_counter_screen_metrics.csv
results/metrics/rejected_fgfr1_offtargets.csv
```

---

## 20. Optimization criteria

Create:

```text
docs/OPTIMIZATION_CRITERIA.md
configs/thresholds.yaml
```

The current optimization criteria must be exactly:

### Positive FGFR2 criteria

```yaml
positive_fgfr2:
  ipsae_target: 1.0
  min_ipsae_elite: 0.85
  min_ipsae_keep: 0.70

  interface_pae_target: 0.0
  max_interface_pae_median_elite: 3.0
  max_interface_pae_median_keep: 4.5
  hard_reject_interface_pae_median: 5.0

  hotspot_residues:
    - A166
    - A169
    - A284

  min_hotspot_total_contacts_elite: 15
  min_hotspot_total_contacts_keep: 8
  require_all_3_hotspots_elite: true
  require_at_least_2_hotspots_keep: true

  min_total_interface_contacts_keep: 25
  prefer_high_fgf_footprint_overlap: true
  max_clash_count_keep: 3
```

### Negative FGFR1 criteria

```yaml
negative_fgfr1:
  max_ipsae_elite: 0.20
  max_ipsae_keep: 0.35

  desired_interface_pae_median_min: 8.0
  acceptable_interface_pae_median_min: 5.0

  max_total_contacts_elite: 3
  max_total_contacts_keep: 8

  reject_if_contacts_ge_and_pae_le:
    contacts: 8
    pae_median: 5.0

  reject_if_contacts_ge: 20
  reject_if_ipsae_ge: 0.35
```

### Wet-lab quality criteria

```yaml
wetlab_quality:
  min_binder_plddt_mean: 80
  min_interface_plddt_mean: 75
  max_unpaired_cys: 0
  max_hydrophobic_run: 5
  min_length: 45
  max_length: 90
  recommended_length: 55-90
```

---

## 21. Ranking formula

Implement:

```text
scripts/17_rank_designs.py
```

Use this transparent score:

```python
def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

score = 0.0

# Positive FGFR2 terms
score += 45.0 * fgfr2_ipsae
score += 20.0 * clamp((5.0 - fgfr2_interface_pae_median) / 5.0)
score += 20.0 * clamp(fgfr2_hotspot_total_heavy_atom_contacts / 20.0)
score += 10.0 * int(fgfr2_all_3_hotspots_contacted)
score += 5.0  * clamp((fgfr2_total_interface_heavy_atom_contacts - 20) / 60.0)
score += 5.0  * clamp((fgfr2_binder_plddt_mean - 70) / 25.0)
score += 5.0  * clamp((fgfr2_interface_plddt_mean - 70) / 25.0)
score += 5.0  * clamp(fgfr2_fgf_footprint_overlap_count / 10.0)

# Negative FGFR1 penalties
score -= 55.0 * fgfr1_ipsae
score -= 25.0 * clamp(fgfr1_total_interface_heavy_atom_contacts / 20.0)

if fgfr1_total_interface_heavy_atom_contacts >= 8 and fgfr1_interface_pae_median is not None and fgfr1_interface_pae_median <= 5.0:
    score -= 75.0

if fgfr1_total_interface_heavy_atom_contacts >= 20:
    score -= 100.0

if fgfr2_interface_pae_median is None or fgfr2_interface_pae_median > 5.0:
    score -= 100.0

if not fgfr2_at_least_2_hotspots_contacted:
    score -= 100.0
```

Hard filters are applied before ranking.

Outputs:

```text
results/ranked/all_designs_scored.csv
results/ranked/all_designs_scored.jsonl
results/ranked/top_50.csv
results/ranked/top_50.md
results/ranked/top_50_for_submission.fasta
results/ranked/top_10_for_manual_review.md
```

---

## 22. Optional Boltz-2 cross-check

Implement:

```text
scripts/18_optional_boltz_crosscheck.py
```

Run only on top 25–50 candidates.

For each candidate, run:

```text
FGFR2 + binder
FGFR1 + binder
```

Record:

```text
boltz_fgfr2_confidence
boltz_fgfr1_confidence
boltz_specificity_delta
boltz_affinity_or_probability_if_available
```

Boltz-2 is secondary. Do not override hard ipSAE/PAE/contact filters.

---

## 23. Top-50 wet-lab/submission packet

Implement:

```text
scripts/19_make_top50_packet.py
scripts/20_make_final_report.py
```

Create:

```text
results/wetlab_packet/top_50_for_submission.fasta
results/wetlab_packet/top_50_summary.csv
results/wetlab_packet/top_50_summary.xlsx
results/wetlab_packet/top_50_human_readable.md
results/wetlab_packet/top_complexes_fgfr2/
results/wetlab_packet/top_complexes_fgfr1/
results/wetlab_packet/pymol/
results/wetlab_packet/design_logs/
results/wetlab_packet/final_report.md
```

Each top-50 candidate must include:

```text
rank
design_id
binder sequence
binder length
FGFR2 ipSAE
FGFR2 interface PAE median/p90
FGFR2 hotspot contacts total
FGFR2 contacts to A166
FGFR2 contacts to A169
FGFR2 contacts to A284
FGFR2 total interface contacts
FGFR2 binder pLDDT
FGFR2 interface pLDDT
FGFR1 ipSAE
FGFR1 interface PAE median/p90 or no-interface
FGFR1 total contacts
FGFR1 confident_offtarget_flag
final selectivity score
PDB path
PyMOL script path
warnings
```

FASTA format:

```fasta
>rank001|design_id=...|fgfr2_ipsae=...|fgfr2_pae=...|fgfr1_ipsae=...|fgfr1_contacts=...
SEQUENCE
```

PyMOL scripts must show:

```text
FGFR2 receptor
binder
hotspots A166/A169/A284
contact residues
FGFR1 counter-screen structure if available
```

---

## 24. Per-design logging

Every generated design must have a JSONL log:

```text
logs/designs/<design_id>.jsonl
```

Each stage appends entries:

```json
{"stage": "rfdiffusion", "status": "generated", "path": "...", "timestamp": "..."}
{"stage": "proteinmpnn", "sequence": "...", "score": 0.0, "timestamp": "..."}
{"stage": "fgfr2_colabfold", "status": "done", "best_model": "...", "timestamp": "..."}
{"stage": "fgfr2_metrics", "ipsae": 0.0, "pae": 0.0, "hotspot_contacts": 0, "timestamp": "..."}
{"stage": "fgfr1_screen", "ipsae": 0.0, "pae": 0.0, "contacts": 0, "rejected": false, "timestamp": "..."}
{"stage": "ranking", "rank": 1, "final_score": 0.0, "timestamp": "..."}
```

Also keep a global event log:

```text
logs/pipeline_events.jsonl
```

---

## 25. Stage explanation documentation

Create:

```text
docs/PIPELINE_STAGES.md
```

It must explain in simple terms:

1. **Dependency analysis**: discovers what Python packages and external tools are needed.
2. **UV environment setup**: creates isolated environments so incompatible ML tools do not break each other.
3. **Cleanup**: removes previous generated results safely.
4. **Receptor preparation**: cleans 1DJS and 1EVT and identifies receptor chains.
5. **FGFR2/FGFR1 alignment**: maps comparable receptor positions to find selectivity opportunities.
6. **Selective hotspot discovery**: finds FGFR2 binding patches that are exposed, protein-interface-like, near the desired hotspots, and not attractive on FGFR1.
7. **RFdiffusion generation**: creates new binder backbones around selected FGFR2 hotspots.
8. **ProteinMPNN sequence design**: turns generated backbones into amino-acid sequences.
9. **Sequence/wet-lab prefiltering**: removes sequences likely to express poorly or aggregate.
10. **FGFR2 AF2/ColabFold scoring**: predicts whether the binder forms a confident FGFR2 complex.
11. **ipSAE/contact scoring**: quantifies interface confidence and hotspot contacts.
12. **FGFR1 counter-screen**: rejects binders predicted to bind FGFR1.
13. **Ranking**: combines FGFR2 strength and FGFR1 avoidance into a transparent score.
14. **Top-50 packet**: creates submission-ready FASTA, structures, reports, and PyMOL visualization.

---

## 26. Runtime estimates and estimator

Create:

```text
docs/RUNTIME_ESTIMATES.md
scripts/estimate_runtime.py
configs/runtime_profiles.yaml
```

Important: runtime varies strongly by GPU model, CUDA/JAX setup, binder length, receptor crop size, ColabFold settings, and whether MSAs/templates are used. Give ranges, not false precision.

For 24 GB GPU, sequential execution, sprint settings:

```yaml
runtime_profile_24gb_sprint:
  rfdiffusion_minutes_per_backbone_range: [0.5, 2.0]
  proteinmpnn_minutes_per_100_sequences_range: [1, 5]
  fgfr2_colabfold_fast_minutes_per_complex_range: [1.0, 4.0]
  fgfr1_colabfold_fast_minutes_per_complex_range: [1.0, 4.0]
  final_rescore_minutes_per_complex_range: [4.0, 12.0]
```

Use scoring budgets. Do **not** AF2-score every sequence if thousands are generated.

Create this table in `docs/RUNTIME_ESTIMATES.md`:

| RFdiffusion backbones | MPNN seq/backbone | Raw sequences | Suggested FGFR2 AF2 budget | Suggested FGFR1 budget | Likely wall time on 24 GB sequential |
|---:|---:|---:|---:|---:|---:|
| 100 | 4 | 400 | 150 | 50 | 6–12 h |
| 200 | 4 | 800 | 250 | 75–100 | 9–18 h |
| 300 | 4 | 1200 | 300 | 100 | 12–24 h |
| 400 | 4 | 1600 | 350 | 125 | 16–30 h |
| 500 | 4 | 2000 | 400 | 150 | 20–36 h |
| 1000 | 4 | 4000 | 600 | 200 | 36–72 h |
| 2000 | 4 | 8000 | 800 | 250 | 72–140 h |
| 3000 | 4 | 12000 | 1000 | 300 | 100–200 h |

For the 12-hour hackathon, recommend:

```text
100 backbones if installation/setup is not already complete.
200 backbones if environments and checkpoints are ready.
300 backbones only if RFdiffusion and ColabFold are already known to run fast on this machine.
```

If the user asks for 1000+ designs, the top script should automatically use budgets and prefiltering rather than scoring all raw sequences.

---

## 27. Sprint mode and production mode

Create:

```text
QUICKSTART_12_HOUR_SPRINT.md
```

Sprint mode:

```yaml
mode: sprint
num_backbones: 100-200
mpnn_sequences_per_backbone: 4
binder_length_range: [55, 90]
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

Production mode:

```yaml
mode: production
num_backbones: 500-3000
mpnn_sequences_per_backbone: 8-16
binder_length_range: [45, 90]
fgfr2_score_budget: 500-1500
fgfr1_score_budget: 200-500
fgfr2_fast_num_models: 1
fgfr2_fast_num_recycles: 3
final_rescore_num_models: 5
final_rescore_num_recycles: 12-24
```

---

## 28. Wet-lab replicability constraints

Before top-50 export, filter and annotate:

```text
- binder length 45–90 aa;
- no long hydrophobic stretches;
- no unpaired cysteine unless deliberately designed;
- reasonable net charge;
- high binder pLDDT;
- no major clashes;
- no impossible buried unsatisfied polar clusters if detectable;
- avoid obvious aggregation motifs;
- output clean FASTA sequences;
- include suggested construct format.
```

Suggested construct:

```text
N-term His6 tag + TEV site + designed binder
```

Wet-lab validation plan in `docs/WETLAB_VALIDATION_PLAN.md`:

```text
1. Synthesize/order top 10–50 binders.
2. Express and purify.
3. Test binding to FGFR2 extracellular D2/D3 by BLI or SPR.
4. Counter-screen against FGFR1 extracellular D2/D3 by the same assay.
5. Run competition assay with FGF1 or relevant FGF ligand to prove receptor blocking.
6. Only then proceed to cell-based FGFR2 pathway assays.
```

Final report must say:

```text
These are computational candidates. No computational score guarantees binding or selectivity. Wet-lab validation against FGFR2 and FGFR1 is mandatory.
```

---

## 29. Human-readable final output

At the end, print:

```text
Pipeline completed.
Top-50 FASTA: results/wetlab_packet/top_50_for_submission.fasta
Top-50 summary: results/wetlab_packet/top_50_human_readable.md
Top-50 CSV: results/wetlab_packet/top_50_summary.csv
PyMOL viewer: results/wetlab_packet/pymol/view_all_top50.pml
Full metrics: results/ranked/all_designs_scored.csv
Rejected FGFR1 off-targets: results/metrics/rejected_fgfr1_offtargets.csv
```

Also write:

```text
results/wetlab_packet/final_report.md
```

with:

```text
- model versions and git commits;
- checkpoints used;
- number of generated backbones;
- number of generated sequences;
- number of FGFR2-scored candidates;
- number of FGFR1-counter-screened candidates;
- number passing hard filters;
- top-50 table;
- wet-lab warnings;
- exact command used to reproduce the run.
```

---

## 30. Implementation quality

All scripts must be:

```text
- resumable;
- well logged;
- dry-run capable where relevant;
- able to run from the top script;
- explicit about missing checkpoints/tools;
- conservative about deleting files;
- deterministic when seeds are provided;
- clear about official versus fallback metrics.
```

Use:

```text
argparse or typer
logging/loguru
pandas/numpy/biopython
YAML configs
JSONL logs
CSV outputs
```

Never silently skip a failed stage unless the stage is explicitly optional.

---

## 31. Final command expected from user

After Codex finishes implementation, the user should be able to run:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/nowhey

bash run_nowhey_pipeline.sh \
  --receptors /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/receptors \
  --target-pdb 1DJS.pdb \
  --offtarget-pdb 1EVT.pdb \
  --mode sprint \
  --num-backbones 200 \
  --mpnn-seqs-per-backbone 4 \
  --fgfr2-score-budget 250 \
  --fgfr1-score-budget 100 \
  --clean-results
```

No additional manual script starts should be required.

If an external checkpoint/license/tool requires manual action, the top script must stop early and print exactly what is missing, where it should be placed, and which upstream documentation to follow.
