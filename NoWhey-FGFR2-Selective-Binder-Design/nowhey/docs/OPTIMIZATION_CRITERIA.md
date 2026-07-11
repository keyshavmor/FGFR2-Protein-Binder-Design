# Optimization Criteria

FGFR2 should have high ipSAE, ideally close to 1.0, low interface PAE/iPAE,
strong total interface contacts, and direct contacts to A166, A169, and A284.
Interface PAE/iPAE below 5 is ideal; below 10 is acceptable.

FGFR1 should have ipSAE close to 0, negligible contacts, and high or absent
interface PAE/iPAE. FGFR1 PAE/iPAE should be above 10 and preferably above 15.
Low FGFR1 PAE is bad when the binder also makes many contacts because that
indicates a confident off-target interface.

Before any binder generation, NoWhey prepares and aligns FGFR2/FGFR1 and
prioritizes high-probability FGFR2 binding hotspots that are not common with
FGFR1. RFdiffusion is then constrained to the selected FGFR2 hotspot patch.

The exact thresholds live in `configs/thresholds.yaml`.

## Peptide Filters

NoWhey treats the designed binder as an orderable peptide/mini-binder and applies
conservative wet-lab filters before ColabFold and again before final export:

- length must be 10-50 aa, with 10 aa as a hard minimum and 50 aa as a hard maximum;
- only canonical amino acids are accepted;
- cysteine is rejected unless a deliberate disulfide design route is added;
- hydrophobic runs longer than 5 residues are rejected;
- net charge must be between -8 and +8;
- single-residue repeats longer than 5 and very low-complexity sequences are rejected;
- high glycine, proline, aromatic content, low charged fraction, and possible
  N-linked glycosylation motifs are reported as warnings.

The machine-readable policy is in `configs/peptide_filters.yaml`, and each
candidate gets `peptide_filter_*` columns in the prefilter, ranking, and top-50
CSV files.
