# CODEX MASTER PROMPT — FGFR2 1DJS Hotspot Binder Design Pipeline v2

You are Codex operating as a senior computational protein-design engineer. Build a complete, runnable, reproducible repository for de novo protein binder design against **FGFR2 from PDB 1DJS chain A** using the uploaded file:

```text
/mnt/data/chain_A_1DJS.pdb
```

The goal is to design a small soluble inhibitor/binder protein that binds the FGFR2 receptor surface around these exact target hotspots:

```text
A:LEU166
A:VAL169
A:ALA284
```

The designed binder should block the target surface in 1DJS while being strongly selective against FGFR1. This is a computational triage pipeline meant to produce **wet-lab-orderable designs**, not merely pretty structures.

---

## 0. Critical scoring direction — do not invert this

For the desired **FGFR2–binder** complex:

```text
FGFR2 ipSAE: as close to 1.0 as possible
FGFR2 interface PAE: much lower than 5 Å; elite median interface PAE <= 3 Å
FGFR2 hotspot contact count: very high
All three hotspots A166/A169/A284 should be contacted if geometrically possible
```

For the undesired **FGFR1–binder** complex:

```text
FGFR1 ipSAE: very low, ideally <= 0.20
FGFR1 interface PAE: > 5 Å, preferably > 8 Å, OR no confident interface detected
FGFR1 contact count: negligible, ideally 0–3 heavy-atom contacts
```

Important interpretation: low FGFR1 interface PAE is **bad** if the binder also makes many contacts to FGFR1, because that means the model confidently predicts off-target binding. If FGFR1 has no contact interface, interface PAE may be undefined; treat undefined/no-interface as acceptable only when contact count is negligible and ipSAE is low.

---

## 1. Scientific design philosophy

Implement a competition-grade but wet-lab-realistic design funnel:

```text
Target preparation and hotspot validation
→ RFdiffusion hotspot-guided binder backbone generation
→ ProteinMPNN sequence design
→ optional CARBonAra sequence diversification
→ AF2/ColabFold complex prediction against FGFR2
→ ipSAE + interface PAE + hotspot contact scoring
→ FGFR1 negative counter-screening
→ optional BindCraft and Boltz-2 cross-validation
→ final wet-lab order packet
```

Rationale:

1. **RFdiffusion** is the primary backbone generator because it supports hotspot-conditioned de novo binder design from target structure alone and has experimental validation.
2. **ProteinMPNN** is the primary sequence designer because it is the standard lightweight inverse-folding step after RFdiffusion-generated backbones.
3. **ColabFold / AlphaFold2-Multimer** is the practical local complex-prediction engine because it is batchable and outputs PAE, pLDDT, ptm/ipTM-like confidence outputs.
4. **ipSAE** is the principal interface score because it uses aligned error information focused on confident inter-chain regions.
5. **FGFR1 counter-screening is mandatory.** No design is acceptable merely because it binds FGFR2; it must also fail to bind FGFR1.
6. **BindCraft** may be used as a parallel route or final rescue route. It is strong but heavier; with a 20 GB GPU it may work only if the target is aggressively trimmed.
7. **PeSTo** should be used as an interface sanity check, not as the generator.
8. **Lemna.bio / LBM-EPFL models**: use PeSTo for interface prediction and CARBonAra as an optional context-aware sequence-design/diversity tool. Do not assume Lemna has public Hugging Face checkpoints; check the Lemna Hugging Face org and fall back to the LBM-EPFL public GitHub repos.

---

## 2. Hardware constraints

Assume:

```text
GPU VRAM: 20 GB
OS: Linux / WSL2 Linux
CUDA: user may have CUDA 12.x
Python: 3.10 or 3.11 preferred depending on the tool
```

Design for 20 GB VRAM by:

1. trimming the FGFR2 target to the local region around hotspots plus a buffer;
2. running small batches;
3. using mixed precision where supported;
4. avoiding unnecessary relaxation during the broad screen;
5. performing expensive relaxation only on final top candidates.

---

## 3. Repository layout to create

Create this repo structure:

```text
fgfr2_hotspot_binder_pipeline/
  README.md
  pyproject.toml
  environment.yml
  configs/
    target.yaml
    thresholds.yaml
    rfdiffusion_fgfr2_hotspots.yaml
    proteinmpnn.yaml
    colabfold.yaml
    bindcraft_fgfr2_hotspots.json
    boltz_fgfr2_screen.yaml
  data/
    input/
      chain_A_1DJS.pdb
    prepared/
    fgfr1/
    fgfr2/
  scripts/
    00_check_environment.py
    01_prepare_target.py
    02_validate_hotspots.py
    03_make_rfdiffusion_commands.py
    04_run_proteinmpnn.py
    05_optional_run_carbonara.py
    06_make_colabfold_fastas.py
    07_parse_colabfold_outputs.py
    08_compute_interface_metrics.py
    09_compute_ipsae_wrapper.py
    10_fgfr1_counter_screen.py
    11_rank_designs.py
    12_make_wetlab_packet.py
    13_make_pymol_sessions.py
  notebooks/
    inspect_hotspots.ipynb
    inspect_top_designs.ipynb
  external/
    README.md
  results/
    rfdiffusion_backbones/
    mpnn_sequences/
    carbonara_sequences/
    colabfold_fgfr2/
    colabfold_fgfr1/
    metrics/
    ranked/
    wetlab_packet/
```

---

## 4. Target preparation

Input target:

```text
data/input/chain_A_1DJS.pdb
```

Hotspots:

```yaml
hotspots:
  - chain: A
    resi: 166
    resn: LEU
  - chain: A
    resi: 169
    resn: VAL
  - chain: A
    resi: 284
    resn: ALA
```

Known CA distances from the uploaded file:

```text
LEU166–VAL169 ≈ 9.61 Å
VAL169–ALA284 ≈ 17.35 Å
LEU166–ALA284 ≈ 23.24 Å
```

Because these hotspots are spatially broad, the pipeline should prefer binders of roughly **55–90 aa** for RFdiffusion, even if the final target is around 50 aa. Include a config option for 45–60 aa as a strict mode, but default to 55–90 aa because all three hotspots are not a tight triangle.

Implement `01_prepare_target.py` to:

1. parse the PDB;
2. verify A166/A169/A284 exist and have the expected residue names;
3. remove waters and non-protein atoms;
4. write a cleaned full chain file;
5. write a cropped hotspot-neighborhood file containing residues with any heavy atom within 18–24 Å of any hotspot;
6. preserve original residue numbering and chain A;
7. generate a PyMOL script visualizing the hotspots.

Output:

```text
data/prepared/fgfr2_1djs_chainA_clean.pdb
data/prepared/fgfr2_1djs_hotspot_crop_18A.pdb
data/prepared/fgfr2_1djs_hotspot_crop_24A.pdb
results/metrics/hotspot_geometry.json
```

Use the 24 Å crop for RFdiffusion if the 18 Å crop loses A284 context.

---

## 5. Hotspot validation with PyMOL and PeSTo

Create `13_make_pymol_sessions.py` and `scripts/pymol_hotspots.pml` containing:

```pymol
load data/prepared/fgfr2_1djs_chainA_clean.pdb, FGFR2
hide everything
show cartoon, FGFR2
color slate, FGFR2
select hotspot_166, chain A and resi 166
select hotspot_169, chain A and resi 169
select hotspot_284, chain A and resi 284
select hotspots, hotspot_166 or hotspot_169 or hotspot_284
show sticks, hotspots
color magenta, hotspots
label hotspots and name CA, "%s%s" % (resn,resi)
show surface, FGFR2
set transparency, 0.45, FGFR2
zoom hotspots, 15
save results/metrics/fgfr2_hotspots_session.pse
```

Also instruct the user to upload these files to PeSTo / pesto.epfl.ch:

```text
data/prepared/fgfr2_1djs_chainA_clean.pdb
data/prepared/fgfr2_1djs_hotspot_crop_24A.pdb
```

PeSTo sanity rule:

```text
Proceed only if the hotspot neighborhood has a credible protein-interface signal, or at least is solvent-exposed enough to be designable.
Do not make PeSTo a hard blocker; use it as a biological sanity check.
```

---

## 6. Model installation and checkpoint selection

Create `external/README.md` that instructs the user to clone/install tools manually or via helper scripts. Include exact model/checkpoint choices.

### 6.1 RFdiffusion

Install from official source:

```bash
git clone https://github.com/RosettaCommons/RFdiffusion external/RFdiffusion
```

Use the official RFdiffusion model checkpoint for binder/complex design. Prefer, in order:

```text
Complex_base_ckpt.pt / Complex_Fold_base_ckpt.pt if available in the current official release
Base_ckpt.pt only as fallback
```

Do not invent checkpoint URLs. Write code that checks for the checkpoint in `external/RFdiffusion/models/` and prints a clear error telling the user to download the official RFdiffusion checkpoints according to the upstream README/documentation.

RFdiffusion command must use:

```text
ppi.hotspot_res=[A166,A169,A284]
```

### 6.2 ProteinMPNN

Install:

```bash
git clone https://github.com/dauparas/ProteinMPNN external/ProteinMPNN
```

Use these weights:

```text
Primary: soluble_model_weights/v_48_020.pt
Secondary diversity: vanilla_model_weights/v_48_020.pt
Optional diversity: vanilla_model_weights/v_48_030.pt if present
```

Use soluble weights first because the final binder must be experimentally expressible and soluble.

### 6.3 ColabFold / AlphaFold2-Multimer

Install local ColabFold using the latest supported method:

```bash
git clone https://github.com/YoshitakaMo/localcolabfold.git external/localcolabfold
cd external/localcolabfold
pixi install && pixi run setup
```

Use:

```text
colabfold_batch --model-type alphafold2_multimer_v3
```

Let LocalColabFold download AlphaFold / AlphaFold-Multimer parameters automatically on the first run unless the user has a preexisting model-params directory.

### 6.4 IPSAE

Install the official IPSAE scorer if available:

```bash
git clone https://github.com/DunbrackLab/IPSAE external/IPSAE
```

If the IPSAE repo API changes, implement a local fallback approximation called `local_interface_confidence_score`, but keep the final CSV column names distinct:

```text
fgfr2_ipsae_official
fgfr2_ipsae_fallback
fgfr1_ipsae_official
fgfr1_ipsae_fallback
```

Never silently report a fallback as official ipSAE.

### 6.5 PeSTo and CARBonAra from Lemna/LBM-EPFL

Check Lemna Hugging Face for public models. If none are public, use:

```bash
git clone https://github.com/LBM-EPFL/PeSTo external/PeSTo
git clone https://github.com/LBM-EPFL/CARBonAra external/CARBonAra
```

Use PeSTo for interface sanity checking and CARBonAra for optional sequence diversification from RFdiffusion backbones. CARBonAra is secondary to ProteinMPNN, not a replacement.

### 6.6 BindCraft optional route

Install:

```bash
git clone https://github.com/martinpacesa/BindCraft external/BindCraft
cd external/BindCraft
bash install_bindcraft.sh --cuda '12.4' --pkg_manager 'conda'
```

Use BindCraft only after trimming the target to the smallest hotspot-containing crop, because 20 GB VRAM may be tight.

### 6.7 Boltz-2 optional cross-check

Install:

```bash
pip install -U 'boltz[cuda]'
```

Use `boltz predict` with default/latest model behavior for independent complex plausibility and affinity/binder probability cross-checking. Do not use Boltz as the primary ranker because the required project metric is ipSAE/PAE/contact based.

---

## 7. RFdiffusion backbone generation

Create `03_make_rfdiffusion_commands.py` that writes shell scripts for RFdiffusion runs.

Default production run:

```bash
python external/RFdiffusion/scripts/run_inference.py \
  inference.input_pdb=data/prepared/fgfr2_1djs_hotspot_crop_24A.pdb \
  inference.output_prefix=results/rfdiffusion_backbones/fgfr2_hotspot \
  inference.num_designs=300 \
  'contigmap.contigs=[A147-360/0 55-90]' \
  'ppi.hotspot_res=[A166,A169,A284]' \
  denoiser.noise_scale_ca=0.5 \
  denoiser.noise_scale_frame=0.5
```

Strict 50 aa run:

```bash
python external/RFdiffusion/scripts/run_inference.py \
  inference.input_pdb=data/prepared/fgfr2_1djs_hotspot_crop_24A.pdb \
  inference.output_prefix=results/rfdiffusion_backbones/fgfr2_hotspot_len50 \
  inference.num_designs=150 \
  'contigmap.contigs=[A147-360/0 45-60]' \
  'ppi.hotspot_res=[A166,A169,A284]' \
  denoiser.noise_scale_ca=0.5 \
  denoiser.noise_scale_frame=0.5
```

Notes:

1. Adjust target residue range `A147-360` automatically based on actual cleaned/cropped PDB residue range.
2. Preserve chain A as target and assign binder as chain B in postprocessing.
3. Generate at least 300 default backbones if time permits; if rushed, generate 100 first.
4. Reject RFdiffusion outputs where the binder is not near all three hotspots by geometry.

---

## 8. ProteinMPNN sequence design

For each RFdiffusion backbone, design only the binder chain. Keep FGFR2 fixed.

Use ProteinMPNN primary command pattern:

```bash
python external/ProteinMPNN/protein_mpnn_run.py \
  --pdb_path <complex_backbone.pdb> \
  --out_folder results/mpnn_sequences/<design_id>/ \
  --num_seq_per_target 8 \
  --sampling_temp "0.1 0.2 0.3" \
  --model_name v_48_020 \
  --use_soluble_model \
  --save_score 1 \
  --seed 37
```

Generate:

```text
8 ProteinMPNN sequences per backbone initially
additional 8 sequences for top 50 backbones
```

Filters before AF2/ColabFold:

```text
binder length 45–90 aa
no glycosylation motif N-X-S/T unless unavoidable
no long hydrophobic patches > 5 residues
no unpaired cysteine unless explicitly designed disulfide
net charge between roughly -8 and +8 for 50–90 aa designs
avoid extreme pI unless justified
```

---

## 9. Optional CARBonAra sequence diversification

Run CARBonAra on top RFdiffusion backbones only, not all designs.

Use it to generate 20–100 alternative sequences per top backbone. Score these exactly like ProteinMPNN designs.

Do not let CARBonAra overwrite ProteinMPNN outputs. Store under:

```text
results/carbonara_sequences/
```

---

## 10. ColabFold / AF2-Multimer scoring

Create FASTA files in paired-chain format:

```fasta
>design_id_fgfr2
FGFR2_TARGET_SEQUENCE:BINDER_SEQUENCE
```

Run FGFR2 positive scoring:

```bash
colabfold_batch \
  --model-type alphafold2_multimer_v3 \
  --num-recycle 12 \
  --num-models 5 \
  --num-seeds 3 \
  --rank multimer \
  --templates \
  results/fastas/fgfr2/ \
  results/colabfold_fgfr2/
```

Then run FGFR1 negative scoring using an FGFR1 receptor comparator:

Preferred FGFR1 source:

```text
PDB 1EVT FGFR1 D2/D3 chain(s), cropped/aligned to the FGFR2 hotspot neighborhood if needed
```

Create equivalent FASTAs:

```fasta
>design_id_fgfr1
FGFR1_COUNTERSCREEN_SEQUENCE:BINDER_SEQUENCE
```

Run:

```bash
colabfold_batch \
  --model-type alphafold2_multimer_v3 \
  --num-recycle 12 \
  --num-models 5 \
  --num-seeds 3 \
  --rank multimer \
  results/fastas/fgfr1/ \
  results/colabfold_fgfr1/
```

Use no templates for the FGFR1 negative run unless explicitly testing template-biased off-target binding.

---

## 11. Interface metrics implementation

Implement `08_compute_interface_metrics.py`.

Input:

```text
predicted complex PDB/CIF
ColabFold JSON/NPZ PAE files
chain IDs for target and binder
hotspot residues
```

Compute:

### Positive FGFR2 metrics

```text
fgfr2_ipsae
fgfr2_interface_pae_median
fgfr2_interface_pae_p10
fgfr2_interface_pae_p90
fgfr2_hotspot_total_heavy_atom_contacts
fgfr2_hotspot_166_contacts
fgfr2_hotspot_169_contacts
fgfr2_hotspot_284_contacts
fgfr2_all_3_hotspots_contacted
fgfr2_hotspot_min_distance_each
fgfr2_total_interface_heavy_atom_contacts
fgfr2_buried_surface_area_if_freesasa_available
fgfr2_binder_plddt_mean
fgfr2_interface_plddt_mean
fgfr2_clash_count
```

### Negative FGFR1 metrics

```text
fgfr1_ipsae
fgfr1_interface_pae_median
fgfr1_interface_pae_p90
fgfr1_total_interface_heavy_atom_contacts
fgfr1_hotspot_like_contacts_if_aligned
fgfr1_buried_surface_area_if_freesasa_available
fgfr1_confident_offtarget_flag
```

Heavy atom contact definition:

```text
target heavy atom within 4.0 Å of binder heavy atom
```

Hotspot contact count:

```text
count all unique heavy atom atom-pairs within 4.0 Å involving A166/A169/A284 and binder atoms
also compute unique binder residues contacting each hotspot
```

Interface PAE definition:

```text
Extract PAE values for target-chain residues that contact binder-chain residues, and binder-chain residues that contact target-chain residues.
Use both directions if PAE is asymmetric; report median and p90.
```

If no interface contacts exist:

```text
interface_pae_median = null
interface_pae_p90 = null
contact_count = 0
```

---

## 12. Hard filters

Create `configs/thresholds.yaml`:

```yaml
positive_fgfr2:
  min_ipsae_elite: 0.85
  min_ipsae_keep: 0.70
  max_interface_pae_median_elite: 3.0
  max_interface_pae_median_keep: 4.5
  max_interface_pae_p90_keep: 6.0
  min_hotspot_total_contacts_elite: 15
  min_hotspot_total_contacts_keep: 8
  require_all_3_hotspots_elite: true
  require_at_least_2_hotspots_keep: true
  min_total_interface_contacts_keep: 25
  max_clash_count_keep: 3

negative_fgfr1:
  max_ipsae_keep: 0.20
  max_total_contacts_keep: 3
  max_total_contacts_soft: 8
  min_interface_pae_median_if_contacts: 8.0
  reject_if_contacts_ge_and_pae_le:
    contacts: 8
    pae_median: 5.0
  reject_if_ipsae_ge: 0.35

wetlab_quality:
  min_binder_plddt_mean: 80
  min_interface_plddt_mean: 75
  max_unpaired_cys: 0
  max_hydrophobic_run: 5
  min_length: 45
  max_length: 90
```

Hard reject if any of the following:

```text
FGFR2 ipSAE < 0.70
FGFR2 median interface PAE > 4.5
FGFR2 hotspot total contacts < 8
fewer than 2 of 3 hotspots contacted
FGFR1 ipSAE > 0.35
FGFR1 contact count >= 8 with median interface PAE <= 5
binder has obvious steric clashes
binder predicted monomer is unfolded / low pLDDT
```

Elite candidate if:

```text
FGFR2 ipSAE >= 0.85
FGFR2 median interface PAE <= 3.0
FGFR2 p90 interface PAE <= 5.0
all 3 hotspots contacted
FGFR2 hotspot total contacts >= 15
FGFR1 ipSAE <= 0.20
FGFR1 contact count <= 3
FGFR1 median interface PAE > 8 OR no interface
binder mean pLDDT >= 85
```

---

## 13. Ranking formula

Implement `11_rank_designs.py`.

Use a transparent ranking score:

```python
score = 0
score += 40 * fgfr2_ipsae
score += 20 * clamp((5.0 - fgfr2_interface_pae_median) / 5.0, 0, 1)
score += 20 * clamp(fgfr2_hotspot_total_contacts / 20.0, 0, 1)
score += 10 * all_3_hotspots_contacted
score += 5  * clamp((fgfr2_binder_plddt_mean - 70) / 25, 0, 1)
score += 5  * clamp((fgfr2_interface_plddt_mean - 70) / 25, 0, 1)

# specificity penalties
score -= 50 * fgfr1_ipsae
score -= 20 * clamp(fgfr1_total_interface_heavy_atom_contacts / 20.0, 0, 1)
if fgfr1_total_interface_heavy_atom_contacts >= 8 and fgfr1_interface_pae_median is not None and fgfr1_interface_pae_median <= 5.0:
    score -= 50
if fgfr2_interface_pae_median > 5.0:
    score -= 100
```

Output:

```text
results/ranked/all_designs_scored.csv
results/ranked/top_100.csv
results/ranked/top_25_for_visual_inspection.csv
results/ranked/top_10_for_wetlab.md
```

---

## 14. Optional BindCraft route

Create a BindCraft target config:

```json
{
  "design_path": "results/bindcraft_fgfr2",
  "binder_name": "FGFR2_A166_A169_A284",
  "starting_pdb": "data/prepared/fgfr2_1djs_hotspot_crop_24A.pdb",
  "chains": "A",
  "target_hotspot_residues": "A166,A169,A284",
  "lengths": "55-90",
  "number_of_final_designs": 20
}
```

If BindCraft fails due to memory:

```text
reduce target crop
reduce binder max length
reduce number of recycles/stages if advanced config allows
continue with RFdiffusion→ProteinMPNN route
```

BindCraft hits must still pass the same FGFR2/ipSAE/FGFR1 counter-screen metrics. Do not accept a BindCraft design just because BindCraft accepts it.

---

## 15. Optional Boltz-2 cross-check

Run Boltz-2 only on top 25–50 designs.

For each top design, create YAML inputs for:

```text
FGFR2 + binder
FGFR1 + binder
binder alone if needed
```

Use:

```bash
boltz predict results/boltz_inputs --use_msa_server
```

Record:

```text
boltz_fgfr2_binder_probability
boltz_fgfr1_binder_probability
boltz_specificity_delta = fgfr2_probability - fgfr1_probability
```

Use Boltz only as secondary evidence. Do not override hard ipSAE/contact/PAE filters.

---

## 16. Wet-lab packet generation

Implement `12_make_wetlab_packet.py`.

For each final top design, output:

```text
Design ID
Binder amino-acid sequence
Length
Predicted complex PDB path
FGFR2 ipSAE
FGFR2 interface PAE median/p90
FGFR2 hotspot contacts by hotspot
FGFR1 ipSAE
FGFR1 interface PAE median/p90 or no-interface
FGFR1 contact count
Solubility warnings
Cysteine warnings
Hydrophobic-run warnings
Recommended construct
Recommended assay plan
```

Recommended construct format:

```text
N-term His6 tag + TEV site + designed binder
or
Designed binder + flexible linker + detection tag
```

Suggested wet-lab validation plan:

1. express/purify top 10–30 binders;
2. first-pass binding assay: BLI or SPR against FGFR2 extracellular D2/D3 target;
3. counter-screen the same binders against FGFR1 extracellular D2/D3;
4. competition assay with FGF1 or FGF10 if available to confirm receptor-blocking behavior;
5. optional cell assay only after purified binding selectivity is confirmed.

Important: computational selectivity is not proof of biological selectivity. The final output must explicitly state that wet-lab validation is required.

---

## 17. README instructions

Create a detailed README with:

```bash
# 1. Prepare target
python scripts/01_prepare_target.py --input data/input/chain_A_1DJS.pdb

# 2. Validate hotspots
python scripts/02_validate_hotspots.py --target data/prepared/fgfr2_1djs_chainA_clean.pdb

# 3. Generate RFdiffusion commands
python scripts/03_make_rfdiffusion_commands.py --mode production

# 4. Run generated RFdiffusion shell script
bash results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh

# 5. ProteinMPNN sequence design
python scripts/04_run_proteinmpnn.py --input results/rfdiffusion_backbones --num-seq-per-backbone 8

# 6. Make ColabFold FASTAs
python scripts/06_make_colabfold_fastas.py

# 7. Run ColabFold positive FGFR2 screen
bash results/colabfold_fgfr2/run_colabfold_fgfr2.sh

# 8. Run FGFR1 negative screen
python scripts/10_fgfr1_counter_screen.py --prepare-only
bash results/colabfold_fgfr1/run_colabfold_fgfr1.sh

# 9. Parse metrics and compute ipSAE
python scripts/07_parse_colabfold_outputs.py
python scripts/08_compute_interface_metrics.py
python scripts/09_compute_ipsae_wrapper.py

# 10. Rank designs
python scripts/11_rank_designs.py

# 11. Make wet-lab packet
python scripts/12_make_wetlab_packet.py --top-n 20
```

---

## 18. Implementation quality requirements

Write production-quality Python:

1. Python 3.10+.
2. Use `argparse` or `typer`.
3. Use `pandas`, `numpy`, `biopython` if needed.
4. Make every script resumable.
5. Never crash silently; print clear errors.
6. Save intermediate CSV/JSON files.
7. Add `--dry-run` to scripts that launch external commands.
8. Add unit-test-like sanity checks for PDB parsing, hotspot existence, and contact counting.
9. Include logging.
10. Include a `QUICKSTART_8_HOUR_SPRINT.md` file.

---

## 19. Eight-hour sprint mode

Create `QUICKSTART_8_HOUR_SPRINT.md` with this practical funnel:

```text
Hour 0–1: install and verify environments; prepare target; PyMOL/PeSTo sanity check
Hour 1–3: generate 100–300 RFdiffusion backbones
Hour 3–4: ProteinMPNN 8 sequences/backbone
Hour 4–6: ColabFold FGFR2 positive screen, smaller batches
Hour 6–7: FGFR1 negative counter-screen on top 100 FGFR2 candidates
Hour 7–8: rank, inspect top 25, produce wet-lab packet
```

Sprint mode settings:

```yaml
rfdiffusion_num_designs: 100
mpnn_sequences_per_backbone: 4
colabfold_num_seeds: 1
colabfold_num_recycles: 6
final_rescore_num_seeds: 3
final_rescore_num_recycles: 12
```

Production mode settings:

```yaml
rfdiffusion_num_designs: 500-2000
mpnn_sequences_per_backbone: 8-16
colabfold_num_seeds: 3-5
colabfold_num_recycles: 12-24
```

---

## 20. Final deliverable

At the end of the pipeline, the user should have:

```text
results/ranked/top_10_for_wetlab.md
results/ranked/top_100.csv
results/wetlab_packet/orderable_sequences.fasta
results/wetlab_packet/top_designs_summary.xlsx or csv
results/wetlab_packet/pymol_sessions/*.pse
results/wetlab_packet/top_complexes/*.pdb
```

The final report must explicitly say:

```text
These are computational candidates. No computational score guarantees binding or selectivity. Wet-lab validation against FGFR2 and FGFR1 is mandatory.
```

