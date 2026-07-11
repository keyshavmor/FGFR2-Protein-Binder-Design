"""PSSM container and helpers.

We optimize a (L, 20) probability tensor where the cysteine column is masked
to zero. Storing it as a leaf tensor with requires_grad=True lets autograd
compute the gradient that AGD then projects back onto the simplex.
"""
from __future__ import annotations

import torch

from ..constants import AA20, CYS_IDX_IN_AA20
from .simplex import project_to_simplex


class PSSMState:
    """Holds the current (L, 20) PSSM. Cysteine column is permanently 0."""

    def __init__(self, pssm: torch.Tensor) -> None:
        if pssm.dim() != 2 or pssm.shape[-1] != 20:
            raise ValueError(f"PSSM must be (L, 20), got {tuple(pssm.shape)}")
        self.pssm = pssm.detach().clone().requires_grad_(True)
        self._mask = torch.ones(20, dtype=torch.bool, device=self.pssm.device)
        self._mask[CYS_IDX_IN_AA20] = False

    def to(self, device) -> "PSSMState":
        """In-place move of the leaf tensor to a device. Preserves leaf-ness and
        autograd tracking. Returns self for chaining."""
        self.pssm.data = self.pssm.data.to(device)
        self._mask = self._mask.to(device)
        return self

    @classmethod
    def uniform(cls, length: int) -> "PSSMState":
        # Uniform over 19 AAs (no cysteine).
        p = torch.zeros(length, 20)
        n = 19
        for i in range(20):
            if i != CYS_IDX_IN_AA20:
                p[:, i] = 1.0 / n
        return cls(p)

    @classmethod
    def from_logprobs(cls, logprobs: torch.Tensor, temperature: float) -> "PSSMState":
        """Temperature-scaled softmax of log-probs, with cysteine masked."""
        logits = logprobs / max(temperature, 1e-6)
        # mask cysteine before softmax
        mask = torch.ones(20, dtype=torch.bool, device=logits.device)
        mask[CYS_IDX_IN_AA20] = False
        masked = torch.where(mask, logits, torch.full_like(logits, -1e9))
        p = torch.softmax(masked, dim=-1)
        return cls(p)

    def mask(self) -> torch.Tensor:
        return self._mask

    def length(self) -> int:
        return self.pssm.shape[0]

    def project(self) -> None:
        with torch.no_grad():
            projected = project_to_simplex(self.pssm.data, mask=self._mask)
            self.pssm.data.copy_(projected)

    def sharpen_log(self, beta: float) -> None:
        """Logarithmic sharpening: p <- normalize(p ** beta) — implemented in log-space."""
        with torch.no_grad():
            logp = torch.log(self.pssm.data.clamp_min(1e-12)) * beta
            mask = self._mask
            logp = torch.where(mask, logp, torch.full_like(logp, -1e9))
            sharp = torch.softmax(logp, dim=-1)
            self.pssm.data.copy_(sharp)

    def argmax_sequence(self) -> str:
        idx = self.pssm.argmax(dim=-1).tolist()
        return "".join(AA20[i] for i in idx)
