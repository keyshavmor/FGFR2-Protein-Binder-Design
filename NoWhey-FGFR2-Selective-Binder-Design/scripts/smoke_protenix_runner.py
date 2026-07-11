"""Smoke test: boot Protenix's InferenceRunner with our LayerNorm shim and
run one forward pass on a small single-chain target. Logs runtime + the
shape/keys of the prediction dict so we know what fields RealProtenix can
expose.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

# CRITICAL: install the shim before any protenix import.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from protein_design import _protenix_patches  # noqa: F401, must come first

import torch  # noqa: E402

# Now safe to import protenix
from configs.configs_base import configs as configs_base  # noqa: E402
from configs.configs_data import data_configs  # noqa: E402
from configs.configs_inference import inference_configs  # noqa: E402
from configs.configs_model_type import model_configs  # noqa: E402
from protenix.config.config import parse_configs  # noqa: E402
from protenix.data.inference.infer_dataloader import InferenceDataset  # noqa: E402
from runner.inference import (  # noqa: E402
    InferenceRunner,
    download_inference_cache,
    update_gpu_compatible_configs,
    update_inference_configs,
)
from typing import Mapping  # noqa: E402


MODEL_NAME = "protenix_mini_default_v0.5.0"


def _build_configs(input_json_path: str, dump_dir: str):
    """Replicate runner.inference.run() config-building, but as a function."""
    base = {**configs_base, **{"data": data_configs}, **inference_configs}
    arg_str = (
        f"--model_name {MODEL_NAME} "
        f"--input_json_path {input_json_path} "
        f"--dump_dir {dump_dir} "
        f"--use_msa false "
        f"--use_template false "
        f"--use_rna_msa false "
    )
    cfg = parse_configs(configs=base, arg_str=arg_str, fill_required_with_null=True)

    base2 = {**configs_base, **{"data": data_configs}, **inference_configs}

    def deep_update(d, u):
        for k, v in u.items():
            if isinstance(v, Mapping) and k in d and isinstance(d[k], Mapping):
                deep_update(d[k], v)
            else:
                d[k] = v
        return d

    deep_update(base2, model_configs[MODEL_NAME])
    cfg = parse_configs(configs=base2, arg_str=arg_str, fill_required_with_null=True)
    cfg = update_gpu_compatible_configs(cfg)
    return cfg


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    out_dir = project / "outputs" / "smoke_runner"
    out_dir.mkdir(parents=True, exist_ok=True)
    input_json = out_dir / "input.json"
    input_json.write_text(json.dumps([{
        "name": "smoke",
        "sequences": [
            {"proteinChain": {
                "sequence": "MKAIFVLNAQHDEAVDNVKEALAAVRAAQGSGRDFRYSAGLNLLLPDTHTAYR",
                "count": 1, "id": ["A"],
            }},
        ],
    }]))

    print(f"[smoke] device count: {torch.cuda.device_count()}")
    if torch.cuda.is_available():
        print(f"[smoke] device: {torch.cuda.get_device_name(0)}")

    print("[smoke] building configs...")
    cfg = _build_configs(str(input_json), str(out_dir))

    print("[smoke] downloading caches/weights (first run only)...")
    t0 = time.time()
    download_inference_cache(cfg)
    print(f"[smoke] download: {time.time() - t0:.1f}s")

    print("[smoke] booting InferenceRunner (this triggers FusedLayerNorm shim)...")
    t0 = time.time()
    runner = InferenceRunner(cfg)
    print(f"[smoke] runner boot: {time.time() - t0:.1f}s")

    print("[smoke] featurizing input...")
    ds = InferenceDataset(cfg)
    sample = ds.inputs[0]
    data, atom_array, _ = ds.process_one(sample)
    print(f"[smoke] N_token={data['N_token'].item()} N_atom={data['N_atom'].item()}")
    cfg2 = update_inference_configs(cfg, data["N_token"].item())
    runner.update_model_configs(cfg2)

    print("[smoke] running runner.predict()...")
    t0 = time.time()
    pred = runner.predict(data)
    print(f"[smoke] predict: {time.time() - t0:.1f}s")
    print(f"[smoke] pred keys: {sorted(pred.keys())}")
    for k, v in pred.items():
        if isinstance(v, torch.Tensor):
            print(f"  {k}: tensor shape={tuple(v.shape)} dtype={v.dtype}")
        elif isinstance(v, dict):
            inner = {kk: (tuple(vv.shape) if isinstance(vv, torch.Tensor) else type(vv).__name__)
                     for kk, vv in v.items()}
            print(f"  {k}: dict {inner}")
        else:
            print(f"  {k}: {type(v).__name__}")

    print("[smoke] DONE")


if __name__ == "__main__":
    main()
