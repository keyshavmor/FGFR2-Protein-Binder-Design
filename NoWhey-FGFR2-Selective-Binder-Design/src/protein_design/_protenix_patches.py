"""Patches that must be installed before any `protenix` import.

Protenix loads a fused-LayerNorm CUDA kernel at import time
(`protenix.model.layer_norm.layer_norm`). On systems without nvcc + CUDA
headers (e.g. LRZ AI Systems GPU nodes — driver but no toolkit), that import
crashes. This module replaces the fused kernel with a `torch.nn.LayerNorm`-
backed shim that has the same signature. Correctness is preserved; only the
fused-kernel speedup is lost.

Import this module FIRST in any code path that will touch protenix:

    from protein_design import _protenix_patches  # noqa: F401
    from protenix...                              # safe to import after
"""
from __future__ import annotations

import numbers
import sys
import types

import torch
from torch.nn import functional as F


_MOD_NAME = "protenix.model.layer_norm.layer_norm"


class _FusedLayerNormShim(torch.nn.Module):
    """torch.nn.LayerNorm with FusedLayerNorm's create_scale/create_offset signature."""

    def __init__(
        self,
        normalized_shape,
        create_scale: bool = True,
        create_offset: bool = True,
        eps: float = 1e-5,
    ) -> None:
        super().__init__()
        if isinstance(normalized_shape, numbers.Integral):
            normalized_shape = (int(normalized_shape),)
        self.normalized_shape = tuple(int(d) for d in normalized_shape)
        self.eps = float(eps)
        self.weight = (
            torch.nn.Parameter(torch.ones(*self.normalized_shape)) if create_scale else None
        )
        self.bias = (
            torch.nn.Parameter(torch.zeros(*self.normalized_shape)) if create_offset else None
        )

    def reset_parameters(self) -> None:
        if self.weight is not None:
            torch.nn.init.ones_(self.weight)
        if self.bias is not None:
            torch.nn.init.zeros_(self.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.layer_norm(x, self.normalized_shape, self.weight, self.bias, self.eps)


def _install() -> None:
    if _MOD_NAME in sys.modules:
        return
    shim = types.ModuleType(_MOD_NAME)
    shim.FusedLayerNorm = _FusedLayerNormShim
    shim.__shim__ = True
    sys.modules[_MOD_NAME] = shim


_install()
