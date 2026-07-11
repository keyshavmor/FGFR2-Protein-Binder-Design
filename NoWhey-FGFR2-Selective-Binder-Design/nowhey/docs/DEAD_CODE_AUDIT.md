# Dead Code And Migration Audit

The obsolete old pipeline folder was removed after moving reusable external tools:

```text
removed: protein_design/NoWhey/fgfr2_hotspot_binder_pipeline/
```

Moved into the new canonical pipeline:

```text
protein_design/nowhey/external/RFdiffusion
protein_design/nowhey/external/PeSTo
protein_design/nowhey/external/IPSAE
protein_design/nowhey/external/CARBonAra
```

Kept intentionally:

```text
protein_design/NoWhey/FGFR2_1DJS_Codex_master_prompt_v3_nowhey_uv.md
protein_design/NoWhey/FGFR2_1DJS_Codex_master_prompt_v2.md
protein_design/NoWhey/FGFR2_1DJS_Copilot_agent_prompt_v2.md
protein_design/NoWhey/targets/chain_A_1DJS.pdb
```

Those files are prompts/reference inputs, not the obsolete executable pipeline.

