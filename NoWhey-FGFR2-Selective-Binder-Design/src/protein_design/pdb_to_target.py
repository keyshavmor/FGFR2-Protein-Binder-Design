"""Build a target YAML from a PDB/CIF file.

Usage:
    pd-target-from-pdb input.pdb \\
        --chain A \\
        --name my_target \\
        --epitope 25:38:2.0 \\
        --epitope 61:79:2.0 \\
        --hidden  39:48:0.0 \\
        --ion Zn:2:40,43,45,48 \\
        --binder-length 20:50 \\
        --out configs/my_target.yaml

Each --epitope/--hidden/--neutral takes start:end:weight. Multiple flags allowed.
Residue numbering is taken from the PDB (`res_id`), not 1-indexed positional.
The output is in a form `load_target` can consume.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import click


# Biotite uses 3-letter codes; ProteinMPNN uses 1-letter, no Cys.
_THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
    "MSE": "M",                          # selenomethionine → Met
}


@dataclass
class _Range:
    start: int
    end: int
    weight: float


def _parse_range(spec: str) -> _Range:
    """Parse 'start:end:weight'."""
    parts = spec.split(":")
    if len(parts) != 3:
        raise click.BadParameter(f"expected start:end:weight, got {spec!r}")
    return _Range(start=int(parts[0]), end=int(parts[1]), weight=float(parts[2]))


def _parse_ion(spec: str) -> dict:
    """Parse 'element:count' or 'element:count:r1,r2,r3'."""
    parts = spec.split(":")
    if len(parts) not in (2, 3):
        raise click.BadParameter(f"expected element:count[:r1,r2,...], got {spec!r}")
    out = {"element": parts[0], "count": int(parts[1])}
    if len(parts) == 3 and parts[2]:
        out["coordinating"] = [int(x) for x in parts[2].split(",")]
    return out


def _extract_chain_sequence(pdb_path: Path, chain: str) -> tuple[str, list[int]]:
    """Return (1-letter sequence, list of res_id ints) for the requested chain."""
    import biotite.structure as struc  # type: ignore

    suffix = pdb_path.suffix.lower()
    if suffix in (".cif", ".mmcif"):
        from biotite.structure.io.pdbx import CIFFile, get_structure
        cif = CIFFile.read(str(pdb_path))
        atoms = get_structure(cif, model=1)
    else:
        from biotite.structure.io.pdb import PDBFile
        pdb = PDBFile.read(str(pdb_path))
        atoms = pdb.get_structure(model=1)

    chain_atoms = atoms[atoms.chain_id == chain]
    if len(chain_atoms) == 0:
        raise click.BadParameter(f"chain {chain!r} not found in {pdb_path}")

    # Pick CA per residue (one row per residue), preserving order.
    ca = chain_atoms[(chain_atoms.atom_name == "CA") & struc.filter_canonical_amino_acids(chain_atoms)]
    seq_chars = []
    res_ids = []
    for res_name, res_id in zip(ca.res_name, ca.res_id):
        one = _THREE_TO_ONE.get(str(res_name).upper())
        if one is None:
            continue   # skip non-canonical
        seq_chars.append(one)
        res_ids.append(int(res_id))
    if not seq_chars:
        raise click.BadParameter(f"no canonical CA atoms found in chain {chain!r}")
    return "".join(seq_chars), res_ids


def _build_yaml(
    *,
    name: str,
    template_path: str | None,
    target_seq: str,
    binder_min: int,
    binder_max: int,
    ranges: list[_Range],
    default_weight: float,
    ions: list[dict],
    notes: str,
) -> str:
    """Render YAML manually (avoids yaml.dump's quoting noise on long sequences)."""
    out = []
    out.append(f"name: {name}")
    out.append(f"template_path: {template_path or 'null'}")
    out.append(f"binder_length_range: [{binder_min}, {binder_max}]")
    if notes:
        out.append(f"notes: |\n  {notes}")
    out.append("")
    out.append("target_sequence: >")
    # 60-char wrap for readability (load_target strips newlines anyway).
    for i in range(0, len(target_seq), 60):
        out.append(f"  {target_seq[i:i+60]}")
    out.append("")
    out.append("contact_weights:")
    out.append(f"  default: {default_weight}")
    if ranges:
        out.append("  ranges:")
        for r in ranges:
            out.append(f"    - {{start: {r.start}, end: {r.end}, weight: {r.weight}}}")
    if ions:
        out.append("")
        out.append("ions:")
        for ion in ions:
            coord = ion.get("coordinating") or []
            if coord:
                out.append(f"  - {{element: {ion['element']}, count: {ion['count']}, coordinating: {coord}}}")
            else:
                out.append(f"  - {{element: {ion['element']}, count: {ion['count']}, coordinating: []}}")
    out.append("")
    return "\n".join(out)


@click.command()
@click.argument("pdb_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--chain", required=True, help="Chain letter to extract (e.g. A).")
@click.option("--name", default=None, help="Target name (default: PDB stem + chain).")
@click.option("--out", "out_path", type=click.Path(), default=None,
              help="Where to write the YAML. Prints to stdout if omitted.")
@click.option("--template-path", default=None,
              help="Optional template PDB path to embed (informational).")
@click.option("--binder-length", "binder_length_str", default="20:50", show_default=True,
              help="Range as min:max for the binder length advisory.")
@click.option("--default-weight", type=float, default=1.0, show_default=True,
              help="Per-residue contact weight for residues not covered by --epitope/--hidden/--neutral.")
@click.option("--epitope", "epitope_specs", multiple=True,
              help="start:end:weight (residue numbering from the PDB). Multiple allowed. Use 2.0 for high-priority.")
@click.option("--hidden", "hidden_specs", multiple=True,
              help="start:end:weight, typically 0.0 (buried/off-limits regions).")
@click.option("--neutral", "neutral_specs", multiple=True,
              help="start:end:weight, typically 1.0 (explicit neutral region).")
@click.option("--ion", "ion_specs", multiple=True,
              help="element:count[:r1,r2,...] e.g. Zn:2:40,43,45,48.")
@click.option("--notes", default="", help="Free-text notes string for the YAML.")
def main(
    pdb_path: str,
    chain: str,
    name: str | None,
    out_path: str | None,
    template_path: str | None,
    binder_length_str: str,
    default_weight: float,
    epitope_specs: tuple[str, ...],
    hidden_specs: tuple[str, ...],
    neutral_specs: tuple[str, ...],
    ion_specs: tuple[str, ...],
    notes: str,
) -> None:
    """Build a target YAML for pd-hallucinate from a PDB/CIF file."""
    p = Path(pdb_path)
    seq, res_ids = _extract_chain_sequence(p, chain)
    click.echo(f"chain {chain}: {len(seq)} residues, res_id range {min(res_ids)}..{max(res_ids)}", err=True)
    click.echo(f"sequence: {seq[:60]}{'...' if len(seq) > 60 else ''}", err=True)

    bl = binder_length_str.split(":")
    if len(bl) != 2:
        raise click.BadParameter(f"--binder-length expected min:max, got {binder_length_str!r}")
    bmin, bmax = int(bl[0]), int(bl[1])

    ranges_pdb = [_parse_range(s) for s in (*epitope_specs, *hidden_specs, *neutral_specs)]
    # Translate PDB res_id ranges → 1-indexed positional ranges (what load_target expects).
    res_id_to_pos = {rid: i + 1 for i, rid in enumerate(res_ids)}
    ranges: list[_Range] = []
    for r in ranges_pdb:
        positions = [res_id_to_pos[rid] for rid in range(r.start, r.end + 1) if rid in res_id_to_pos]
        if not positions:
            click.echo(f"warning: range {r.start}:{r.end} has no canonical residues in chain {chain}", err=True)
            continue
        ranges.append(_Range(start=min(positions), end=max(positions), weight=r.weight))

    # Same translation for ion `coordinating` lists.
    ions = []
    for s in ion_specs:
        ion = _parse_ion(s)
        if "coordinating" in ion:
            ion["coordinating"] = [res_id_to_pos[rid] for rid in ion["coordinating"] if rid in res_id_to_pos]
        ions.append(ion)

    yaml_text = _build_yaml(
        name=name or f"{p.stem}_{chain}",
        template_path=template_path,
        target_seq=seq,
        binder_min=bmin,
        binder_max=bmax,
        ranges=ranges,
        default_weight=default_weight,
        ions=ions,
        notes=notes,
    )

    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(yaml_text)
        click.echo(f"wrote {out_path}", err=True)
    else:
        click.echo(yaml_text)


if __name__ == "__main__":
    main()
