# Pipeline Stages

1. **Dependency analysis** discovers Python packages and external tool files.
2. **UV environment setup** uses isolated stage environments when requested.
3. **Cleanup** removes previous generated `results/`, `work/`, and `logs/` safely.
4. **Receptor preparation** cleans 1DJS and 1EVT and validates A166/A169/A284.
5. **FGFR2/FGFR1 alignment** maps comparable receptor positions.
6. **Selective hotspot discovery** finds exposed FGFR2 patches near the desired hotspots and penalizes FGFR1-like positions.
7. **RFdiffusion generation** creates hotspot-guided binder backbone commands.
8. **ProteinMPNN sequence design** turns generated backbones into amino-acid sequences.
9. **Sequence/wet-lab prefiltering** removes poor length, charge, cysteine, and hydrophobic-run candidates.
10. **FGFR2 AF2/ColabFold scoring** predicts FGFR2-binder complexes.
11. **ipSAE/contact scoring** quantifies interface confidence and hotspot contacts.
12. **FGFR1 counter-screen** rejects confident off-target binders.
13. **Ranking** combines FGFR2 strength and FGFR1 avoidance.
14. **Top-50 packet** writes FASTA, tables, reports, logs, and PyMOL scripts.

