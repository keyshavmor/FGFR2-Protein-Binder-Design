"""Target specification: load YAML defining the target chain, ions, template,
binder length range, and per-residue contact weights."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class IonSpec:
    element: str          # e.g. "Zn"
    count: int            # how many ions to include
    coordinating: list[int] = field(default_factory=list)  # target residues that coordinate the ion


@dataclass
class TargetSpec:
    """Target specification loaded from YAML."""
    name: str
    template_path: str | None              # path to NMR/X-ray template (e.g. 2LGV)
    target_sequence: str                   # 1-letter sequence of target chain
    binder_length_range: tuple[int, int]   # min, max binder length
    contact_weights: list[float]           # per-residue, len == len(target_sequence)
    ions: list[IonSpec] = field(default_factory=list)
    notes: str = ""

    def __post_init__(self) -> None:
        if len(self.contact_weights) != len(self.target_sequence):
            raise ValueError(
                f"contact_weights length ({len(self.contact_weights)}) does not match "
                f"target_sequence length ({len(self.target_sequence)})"
            )
        if self.binder_length_range[0] > self.binder_length_range[1]:
            raise ValueError("binder_length_range min > max")
        if self.binder_length_range[0] < 1:
            raise ValueError("binder_length_range min must be >= 1")
        for ion in self.ions:
            if ion.count < 1:
                raise ValueError(f"ion {ion.element!r} count must be >= 1")
            bad = [pos for pos in ion.coordinating if pos < 1 or pos > len(self.target_sequence)]
            if bad:
                raise ValueError(
                    f"ion {ion.element!r} has coordinating positions outside "
                    f"1..{len(self.target_sequence)}: {bad}"
                )


def load_target(path: str | Path) -> TargetSpec:
    p = Path(path)
    with p.open() as f:
        cfg = yaml.safe_load(f)

    weights_cfg = cfg["contact_weights"]
    target_seq = "".join(cfg["target_sequence"].split())  # strip any whitespace/newlines from YAML
    contact_weights = _expand_contact_weights(weights_cfg, len(target_seq))

    ions = [IonSpec(**ion) for ion in cfg.get("ions", [])]

    return TargetSpec(
        name=cfg["name"],
        template_path=cfg.get("template_path"),
        target_sequence=target_seq,
        binder_length_range=tuple(cfg["binder_length_range"]),
        contact_weights=contact_weights,
        ions=ions,
        notes=cfg.get("notes", ""),
    )


def _expand_contact_weights(spec: dict | list, n_residues: int) -> list[float]:
    """Accept either an explicit per-residue list or a {default, ranges:[{start,end,weight}]} dict."""
    if isinstance(spec, list):
        return [float(w) for w in spec]
    if not isinstance(spec, dict):
        raise TypeError(f"contact_weights must be list or dict, got {type(spec)}")

    default = float(spec.get("default", 1.0))
    weights = [default] * n_residues
    for rng in spec.get("ranges", []):
        start = int(rng["start"])           # 1-indexed inclusive
        end = int(rng["end"])               # 1-indexed inclusive
        weight = float(rng["weight"])
        if start < 1:
            raise ValueError(f"contact weight range start must be >= 1, got {start}")
        if end < start:
            raise ValueError(f"contact weight range end {end} is before start {start}")
        if end > n_residues:
            raise ValueError(
                f"contact weight range {start}:{end} exceeds target length {n_residues}"
            )
        for i in range(start - 1, end):
            weights[i] = weight
    return weights
