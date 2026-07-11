"""Amino-acid alphabet and shared constants."""
from __future__ import annotations

# 20 canonical AAs. We keep a 20-letter master alphabet so we can interoperate
# with SolubleMPNN (which uses the standard alphabet) while masking cysteine
# in the PSSM.
AA20 = "ACDEFGHIKLMNPQRSTVWY"
AA20_TO_IDX = {a: i for i, a in enumerate(AA20)}

# Designable alphabet excludes cysteine.
AA19 = "ADEFGHIKLMNPQRSTVWY"
AA19_TO_IDX = {a: i for i, a in enumerate(AA19)}

CYS_IDX_IN_AA20 = AA20_TO_IDX["C"]

# Mapping designable index -> AA20 index (for projecting PSSM into 20-d).
AA19_TO_AA20 = [AA20_TO_IDX[a] for a in AA19]
