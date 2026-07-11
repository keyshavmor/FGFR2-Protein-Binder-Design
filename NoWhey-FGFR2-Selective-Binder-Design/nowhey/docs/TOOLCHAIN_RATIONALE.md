# Toolchain Rationale

- PeSTo and geometry analysis identify selective receptor patches before design.
- RFdiffusion is the primary hotspot-conditioned backbone generator.
- ProteinMPNN is the primary sequence designer, with soluble weights preferred.
- CARBonAra is optional for sequence diversity.
- ColabFold/AF2-Multimer is the practical high-throughput scoring engine.
- Official ipSAE is the primary interface-confidence score when available.
- Boltz-2 is optional independent cross-checking for finalists.
- BindCraft is optional rescue work because local setup can be heavier.

