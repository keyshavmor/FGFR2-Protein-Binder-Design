# GitHub Copilot Agent Prompt — FGFR2 1DJS Hotspot Binder Pipeline v2

You are GitHub Copilot Agent inside a new repository. Implement an end-to-end computational protein binder design pipeline for **FGFR2 chain A from PDB 1DJS**, using the uploaded target file:

```text
/mnt/data/chain_A_1DJS.pdb
```

The designed binder should target these FGFR2 hotspot residues:

```text
A:LEU166
A:VAL169
A:ALA284
```

The design objective is a wet-lab-plausible inhibitor protein that binds FGFR2 strongly at those hotspots while avoiding FGFR1 binding.

---

## Non-negotiable scoring logic

For FGFR2 positive binding:

```text
FGFR2 ipSAE: maximize, ideally close to 1.0
FGFR2 interface PAE: minimize, much lower than 5 Å; elite median <= 3 Å
FGFR2 hotspot contact count: maximize
Contact all three hotspots A166/A169/A284 if possible
```

For FGFR1 negative counter-screening:

```text
FGFR1 ipSAE: minimize, ideally <= 0.20
FGFR1 interface PAE: should be > 5 Å, preferably > 8 Å, OR no interface should be detected
FGFR1 contact count: negligible, ideally <= 3 heavy-atom contacts
```

If FGFR1 has many contacts and low PAE, reject the design. That is a confident off-target prediction.

---

## Pipeline to implement

Build this funnel:

```text
Prepare FGFR2 target
→ validate hotspots and crop target
→ generate RFdiffusion hotspot-conditioned binder backbones
→ design binder sequences with ProteinMPNN
→ optionally diversify top backbones with CARBonAra
→ score FGFR2 complexes with ColabFold / AF2-Multimer
→ compute ipSAE, interface PAE, contact counts
→ counter-screen against FGFR1
→ rank designs
→ emit wet-lab order packet
```

Optional parallel/cross-check tools:

```text
PeSTo: interface sanity check
BindCraft: optional alternative binder generation route on cropped target
Boltz-2: optional independent top-design cross-check
```

---

## Create repository structure

```text
configs/
  target.yaml
  thresholds.yaml
  rfdiffusion_fgfr2_hotspots.yaml
  proteinmpnn.yaml
  colabfold.yaml
  bindcraft_fgfr2_hotspots.json

data/
  input/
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

results/
  rfdiffusion_backbones/
  mpnn_sequences/
  colabfold_fgfr2/
  colabfold_fgfr1/
  metrics/
  ranked/
  wetlab_packet/

README.md
QUICKSTART_8_HOUR_SPRINT.md
pyproject.toml
environment.yml
```

---

## Model/tool choices and checkpoints

Use these tools and default checkpoints.

### RFdiffusion

Clone:

```bash
git clone https://github.com/RosettaCommons/RFdiffusion external/RFdiffusion
```

Use official complex/binder checkpoint if present:

```text
Complex_base_ckpt.pt or Complex_Fold_base_ckpt.pt
```

Fallback only if complex checkpoint is unavailable:

```text
Base_ckpt.pt
```

Hotspot flag must be:

```text
ppi.hotspot_res=[A166,A169,A284]
```

### ProteinMPNN

Clone:

```bash
git clone https://github.com/dauparas/ProteinMPNN external/ProteinMPNN
```

Use:

```text
Primary: soluble_model_weights/v_48_020.pt
Secondary: vanilla_model_weights/v_48_020.pt
Optional diversity: vanilla_model_weights/v_48_030.pt if available
```

### ColabFold / AlphaFold2-Multimer

Install LocalColabFold and use:

```text
alphafold2_multimer_v3
```

Use latest localcolabfold install method with pixi. Let weights download on first run unless a model-param path is configured.

### IPSAE

Clone official scorer:

```bash
git clone https://github.com/DunbrackLab/IPSAE external/IPSAE
```

Wrap it in `09_compute_ipsae_wrapper.py`. If official scoring fails, compute a fallback metric but never label fallback as official ipSAE.

### Lemna.bio / LBM-EPFL tools

Check Lemna Hugging Face. If no public checkpoints are available, use:

```bash
git clone https://github.com/LBM-EPFL/PeSTo external/PeSTo
git clone https://github.com/LBM-EPFL/CARBonAra external/CARBonAra
```

Use PeSTo for interface-patch sanity and CARBonAra only for optional sequence diversification.

### BindCraft optional

Clone:

```bash
git clone https://github.com/martinpacesa/BindCraft external/BindCraft
```

Because GPU VRAM is 20 GB, use only with cropped target and do not make it mandatory.

### Boltz-2 optional

Install:

```bash
pip install -U 'boltz[cuda]'
```

Use only as secondary cross-check on top 25–50 designs.

---

## Target config

Create `configs/target.yaml`:

```yaml
target_name: fgfr2_1djs_chainA
input_pdb: data/input/chain_A_1DJS.pdb
target_chain: A
hotspots:
  - {chain: A, resi: 166, resn: LEU}
  - {chain: A, resi: 169, resn: VAL}
  - {chain: A, resi: 284, resn: ALA}
preferred_binder_length_range: [55, 90]
strict_binder_length_range: [45, 60]
contact_cutoff_angstrom: 4.0
crop_radius_angstrom_default: 24.0
```

Known CA distances:

```text
LEU166–VAL169 ≈ 9.61 Å
VAL169–ALA284 ≈ 17.35 Å
LEU166–ALA284 ≈ 23.24 Å
```

Because A284 is distant from A166/A169, default binder length should be 55–90 aa. Strict 45–60 aa mode may miss A284.

---

## Threshold config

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

---

## Implement scripts

### `01_prepare_target.py`

Must:

1. copy `/mnt/data/chain_A_1DJS.pdb` into `data/input/` if not already present;
2. parse residues with Biopython or a robust PDB parser;
3. verify A166=LEU, A169=VAL, A284=ALA;
4. remove waters/heteroatoms;
5. write cleaned PDB;
6. write 18 Å and 24 Å hotspot crops preserving original numbering;
7. write `results/metrics/hotspot_geometry.json`.

### `02_validate_hotspots.py`

Must compute:

```text
hotspot solvent exposure approximate proxy
CA distances
nearest neighbor residues
whether hotspots are present in crop
```

### `03_make_rfdiffusion_commands.py`

Write RFdiffusion shell scripts.

Production command template:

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

Strict-length command template:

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

Auto-detect the actual target residue range from the cleaned/cropped PDB instead of hardcoding A147-360 if possible.

### `04_run_proteinmpnn.py`

Run ProteinMPNN on RFdiffusion backbones.

Use:

```bash
--model_name v_48_020
--use_soluble_model
--num_seq_per_target 8
--sampling_temp "0.1 0.2 0.3"
```

Design only binder chain; keep FGFR2 fixed.

### `06_make_colabfold_fastas.py`

Create paired FASTAs:

```fasta
>design_id_fgfr2
FGFR2SEQ:BINDERSEQ
```

and later:

```fasta
>design_id_fgfr1
FGFR1SEQ:BINDERSEQ
```

### `07_parse_colabfold_outputs.py`

Parse:

```text
PDB/CIF predictions
ranking JSON
PAE JSON/NPZ
pLDDT fields
chain breaks
```

### `08_compute_interface_metrics.py`

Compute heavy-atom contacts with cutoff 4.0 Å.

For FGFR2:

```text
hotspot_166_contacts
hotspot_169_contacts
hotspot_284_contacts
hotspot_total_contacts
all_3_hotspots_contacted
total_interface_contacts
interface_pae_median
interface_pae_p90
binder_plddt_mean
interface_plddt_mean
clash_count
```

For FGFR1:

```text
total_interface_contacts
interface_pae_median
interface_pae_p90
confident_offtarget_flag
```

### `09_compute_ipsae_wrapper.py`

Call official IPSAE repo if installed. Save:

```text
fgfr2_ipsae_official
fgfr1_ipsae_official
```

If unavailable, compute fallback and mark clearly:

```text
fgfr2_ipsae_fallback
fgfr1_ipsae_fallback
```

### `10_fgfr1_counter_screen.py`

Prepare FGFR1 comparator target.

Preferred source:

```text
PDB 1EVT FGFR1 D2/D3 domain
```

If internet/PDB fetching is unavailable, allow user to provide `data/fgfr1/fgfr1_counter.pdb`.

Run the exact same binder sequences against FGFR1. Reject off-targets.

### `11_rank_designs.py`

Use this score:

```python
score = 0
score += 40 * fgfr2_ipsae
score += 20 * clamp((5.0 - fgfr2_interface_pae_median) / 5.0, 0, 1)
score += 20 * clamp(fgfr2_hotspot_total_contacts / 20.0, 0, 1)
score += 10 * int(all_3_hotspots_contacted)
score += 5 * clamp((fgfr2_binder_plddt_mean - 70) / 25, 0, 1)
score += 5 * clamp((fgfr2_interface_plddt_mean - 70) / 25, 0, 1)
score -= 50 * fgfr1_ipsae
score -= 20 * clamp(fgfr1_total_interface_heavy_atom_contacts / 20.0, 0, 1)
if fgfr1_total_interface_heavy_atom_contacts >= 8 and fgfr1_interface_pae_median is not None and fgfr1_interface_pae_median <= 5.0:
    score -= 50
if fgfr2_interface_pae_median > 5.0:
    score -= 100
```

### `12_make_wetlab_packet.py`

Emit:

```text
results/wetlab_packet/orderable_sequences.fasta
results/wetlab_packet/top_10_for_wetlab.md
results/wetlab_packet/top_designs_summary.csv
results/wetlab_packet/top_complexes/*.pdb
```

Include warnings for:

```text
unpaired cysteines
hydrophobic runs
extreme net charge
low pLDDT
FGFR1 off-target signal
failure to contact all hotspots
```

Recommended validation plan must include:

```text
BLI/SPR FGFR2 binding
BLI/SPR FGFR1 counter-screen
competition assay with FGF1 or FGF ligand if available
expression/purification QC
```

---

## README quickstart

Include:

```bash
python scripts/00_check_environment.py
python scripts/01_prepare_target.py --input /mnt/data/chain_A_1DJS.pdb
python scripts/02_validate_hotspots.py
python scripts/03_make_rfdiffusion_commands.py --mode sprint
bash results/rfdiffusion_backbones/run_rfdiffusion_fgfr2_hotspots.sh
python scripts/04_run_proteinmpnn.py --num-seq-per-backbone 4
python scripts/06_make_colabfold_fastas.py --target fgfr2
bash results/colabfold_fgfr2/run_colabfold_fgfr2.sh
python scripts/07_parse_colabfold_outputs.py --target fgfr2
python scripts/08_compute_interface_metrics.py --target fgfr2
python scripts/09_compute_ipsae_wrapper.py --target fgfr2
python scripts/10_fgfr1_counter_screen.py --prepare-only
bash results/colabfold_fgfr1/run_colabfold_fgfr1.sh
python scripts/07_parse_colabfold_outputs.py --target fgfr1
python scripts/08_compute_interface_metrics.py --target fgfr1
python scripts/09_compute_ipsae_wrapper.py --target fgfr1
python scripts/11_rank_designs.py
python scripts/12_make_wetlab_packet.py --top-n 20
```

---

## 8-hour sprint settings

Use these defaults for `--mode sprint`:

```yaml
rfdiffusion_num_designs: 100
mpnn_sequences_per_backbone: 4
colabfold_num_seeds: 1
colabfold_num_recycles: 6
final_rescore_top_n: 25
final_rescore_num_seeds: 3
final_rescore_num_recycles: 12
```

Use these for `--mode production`:

```yaml
rfdiffusion_num_designs: 500
mpnn_sequences_per_backbone: 8
colabfold_num_seeds: 3
colabfold_num_recycles: 12
final_rescore_top_n: 100
```

---

## Final warning in generated reports

Every final report must include this exact statement:

```text
These are computational candidates. No computational score guarantees binding, inhibition, expression, or selectivity. Wet-lab validation against FGFR2 and FGFR1 is mandatory before biological claims can be made.
```

