"""Real SolubleMPNN adapter.

Uses the original ProteinMPNN implementation (vendored at
`third_party/ProteinMPNN/`) loaded with the SolubleMPNN weights at
`third_party/ProteinMPNN/soluble_model_weights/v_48_020.pt`.

Pipeline contract: produces per-residue, per-AA log-probabilities of shape
(L, 20) over the alphabet `ACDEFGHIKLMNPQRSTVWY`. ProteinMPNN's native vocab
is 21 (with a trailing 'X'); we drop column 20 and renormalize.

We expose two scoring modes:
  - logprobs(coords): unconditional marginal logprobs (S set to zeros, single
    forward pass, fixed decoding-order seed). Cheap, used by the reseeding
    step and the IF-NLL loss term.
  - score(coords, seq): same as logprobs but ignores `seq` (kept for API
    parity with the abstract base).

Coordinate input shape: (L, 4, 3) with atoms ordered [N, CA, C, O].
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

from .base import InverseFoldingOracle


# ProteinMPNN's vocab order. First 20 entries match our AA20.
_MPNN_ALPHABET = "ACDEFGHIKLMNPQRSTVWYX"


class RealSolubleMPNN(InverseFoldingOracle):
    """Frozen SolubleMPNN scoring oracle.

    Args:
        proteinmpnn_repo: path to the cloned ProteinMPNN repo (must contain
            `protein_mpnn_utils.py` at the top level).
        weights_subpath: relative path to a soluble checkpoint inside the repo.
        device: torch device.
        seed: fixes the decoding-order randomness so logprobs are reproducible.
    """

    def __init__(
        self,
        proteinmpnn_repo: str = "third_party/ProteinMPNN",
        weights_subpath: str = "soluble_model_weights/v_48_020.pt",
        device: str = "cpu",
        seed: int = 0,
    ) -> None:
        self.repo = Path(proteinmpnn_repo).resolve()
        self.weights = self.repo / weights_subpath
        if not self.weights.exists():
            raise FileNotFoundError(f"weights not found: {self.weights}")
        self.device = torch.device(device)
        self.seed = seed
        self._model = self._load()

    def _load(self):
        if str(self.repo) not in sys.path:
            sys.path.insert(0, str(self.repo))
        from protein_mpnn_utils import ProteinMPNN  # type: ignore

        ckpt = torch.load(self.weights, map_location=self.device, weights_only=False)
        k_neighbors = int(ckpt.get("num_edges", 48))
        # Soluble v_48_020 hyperparams (standard ProteinMPNN config).
        model = ProteinMPNN(
            num_letters=21,
            node_features=128,
            edge_features=128,
            hidden_dim=128,
            num_encoder_layers=3,
            num_decoder_layers=3,
            vocab=21,
            k_neighbors=k_neighbors,
            augment_eps=0.0,           # disable input-coord noise at inference
            dropout=0.0,
            ca_only=False,
        )
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        for p in model.parameters():
            p.requires_grad_(False)
        return model.to(self.device)

    @torch.no_grad()
    def logprobs(self, coords: torch.Tensor) -> torch.Tensor:
        """Unconditional per-residue logprobs over AA20 from backbone coords.

        Args:
            coords: (L, 4, 3) backbone atoms ordered [N, CA, C, O].
        Returns:
            (L, 20) tensor of log-probabilities (rows sum to 1 in probability space
            after dropping the 'X' channel and renormalizing).
        """
        if coords.dim() != 3 or coords.shape[1] < 4 or coords.shape[-1] != 3:
            raise ValueError(
                f"coords must be (L, >=4, 3) backbone tensor; got {tuple(coords.shape)}"
            )
        coords = coords[:, :4, :].to(self.device).float()         # [L, 4, 3]
        L = coords.shape[0]
        X = coords.unsqueeze(0)                                    # [1, L, 4, 3]
        S = torch.zeros(1, L, dtype=torch.long, device=self.device)
        mask = torch.ones(1, L, device=self.device)
        chain_M = torch.ones(1, L, device=self.device)             # all designable
        residue_idx = torch.arange(L, device=self.device).unsqueeze(0)
        chain_encoding_all = torch.ones(1, L, dtype=torch.long, device=self.device)
        gen = torch.Generator(device=self.device).manual_seed(self.seed)
        randn = torch.randn(1, L, generator=gen, device=self.device)

        log_probs_21 = self._model(
            X, S, mask, chain_M, residue_idx, chain_encoding_all, randn
        )                                                          # [1, L, 21]
        log_probs_21 = log_probs_21.squeeze(0)                     # [L, 21]

        # Drop the trailing 'X' column and renormalize over the 20 standard AAs.
        log_probs_20 = log_probs_21[:, :20]
        log_probs_20 = log_probs_20 - torch.logsumexp(log_probs_20, dim=-1, keepdim=True)
        return log_probs_20

    def score(
        self,
        coords: torch.Tensor,
        seq: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """API-compat wrapper. `seq` is ignored — we always return marginals."""
        return self.logprobs(coords)
