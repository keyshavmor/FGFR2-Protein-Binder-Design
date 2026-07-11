# Proteinix / Protenix PXDesign Standalone Server

This folder contains a local wrapper around the official ByteDance Protenix
team PXDesign code for de novo protein-binder design.

PXDesign is the protein design package used by the Protenix web server. The
local setup here follows the upstream documented Docker path and calls the
official `pxdesign` CLI inside Docker.

## Prepared 1DJS Design Task

The requested task is in `inputs/1DJS_A0_binder50.yaml`.

- PDB code: `1DJS`
- Target file: `targets/1DJS.cif`
- Input chain: `A`
- PXDesign output target chain: `A0`
- Crop: `1-216`
- Hotspots: `138, 20, 23`
- Binder length: `50`

PXDesign YAML uses the chain ID from the input mmCIF (`A`). PXDesign output
CIF files relabel target chains as `A0`, `B0`, etc., in the order given in the
YAML.

## One-Time Setup

Build the Docker image:

```bash
cd /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/Proteinix-Standalone-Server
chmod +x bin/*.sh
bin/setup_pxdesign_docker.sh
```

Download required PXDesign tool weights:

```bash
bin/download_pxdesign_weights.sh
```

This can be large because PXDesign downloads AF2 and ProteinMPNN resources.
PXDesign also downloads Protenix/PXDesign checkpoints automatically on first
run.

## Run The Requested 1DJS Job

```bash
cd /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/Proteinix-Standalone-Server
bin/run_1djs_design.sh
```

By default this runs `N_sample=10` in PXDesign `extended` mode:

```bash
N_SAMPLE=10 bin/run_1djs_design.sh
```

Results are written under:

```text
runs/1DJS_A0_binder50/design_outputs/1DJS_A0_binder50/
```

Start with `summary.csv` in that folder.

## Start The Local UI Server

The UI is intentionally minimal. It submits the same official PXDesign CLI
workflow: `check-input`, `parse-target`, then `pipeline`.

```bash
cd /home/mandalorian/ETH/Bioinformatics/FutureOfHealth/protein_design/Proteinix-Standalone-Server
bin/start_server.sh
```

Default address on the server:

```text
http://127.0.0.1:8765
```

## Access Over VPN + SSH

Recommended SSH tunnel from your laptop:

```bash
ssh -L 8765:127.0.0.1:8765 <your-ssh-user>@<server-vpn-hostname-or-ip>
```

Then open this on your laptop:

```text
http://127.0.0.1:8765
```

If the machine firewall/VPN allows direct access and you explicitly want the
server to listen beyond localhost:

```bash
HOST=0.0.0.0 PORT=8765 bin/start_server.sh
```

Then visit:

```text
http://<server-vpn-ip>:8765
```

The SSH tunnel is safer because the UI can launch GPU jobs.

## Useful Commands

Validate the YAML:

```bash
bin/run_pxdesign.sh check-input --yaml inputs/1DJS_A0_binder50.yaml
```

Generate visual crop/hotspot debug files:

```bash
bin/run_pxdesign.sh parse-target --yaml inputs/1DJS_A0_binder50.yaml -o runs/1DJS_A0_binder50_debug
```

Run the documented extended pipeline directly:

```bash
bin/run_pxdesign.sh pipeline \
  --preset extended \
  -i inputs/1DJS_A0_binder50.yaml \
  -o runs/1DJS_A0_binder50 \
  --N_sample 10 \
  --dtype bf16 \
  --use_fast_ln True \
  --use_deepspeed_evo_attention True
```

## Troubleshooting

If Docker cannot pull the official Protenix base image and reports a timeout
for `ai4s-cn-beijing.cr.volces.com/infra/protenix:v0.0.3`, retry the setup
when the server has an internet route to that registry:

```bash
docker pull ai4s-cn-beijing.cr.volces.com/infra/protenix:v0.0.3
bin/setup_pxdesign_docker.sh
```

If `bf16` or DeepSpeed Evo attention is unsupported on the local GPU/runtime,
use:

```bash
DTYPE=fp32 USE_DEEPSPEED_EVO_ATTENTION=False bin/run_1djs_design.sh
```

## Notes From PXDesign Documentation

- PXDesign supports `.cif` and `.pdb`, but the docs strongly recommend mmCIF.
- PXDesign uses canonical mmCIF `label_seq_id` for crop and hotspot indices.
- Extended mode uses Protenix and AF2-IG filtering and needs MSA for target
  chains. If no MSA path is supplied, PXDesign can search automatically.
- The first run can be slow because checkpoints download and kernels compile.

Official sources:

- PXDesign repository: https://github.com/bytedance/PXDesign
- PXDesign project page: https://protenix.github.io/pxdesign/
- Protenix server: https://protenix-server.com/
