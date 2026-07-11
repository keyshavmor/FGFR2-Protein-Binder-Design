#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

bash stage_pipelines/02_rfdiffusion.sh --preflight-only --force --mode sprint --num-backbones 2

[[ -s results/status/02_rfdiffusion_preflight.json ]] || {
  echo "Missing RFdiffusion preflight status file" >&2
  exit 1
}

grep -q '"status": "ok"' results/status/02_rfdiffusion_preflight.json

echo "smoke_stage_runners passed"

