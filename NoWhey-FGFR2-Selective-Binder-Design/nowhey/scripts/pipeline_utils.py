from __future__ import annotations

import csv
import json
import math
import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

AA3_TO_1 = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
    "MSE": "M",
}

HYDROPHOBIC = set("AILMFWVY")
POSITIVE = set("KRH")
NEGATIVE = set("DE")
CANONICAL_AA = set("ACDEFGHIKLMNPQRSTVWY")

RESIDUE_CLASS = {
    "ALA": "hydrophobic", "VAL": "hydrophobic", "LEU": "hydrophobic", "ILE": "hydrophobic",
    "MET": "hydrophobic", "PHE": "aromatic", "TYR": "aromatic", "TRP": "aromatic",
    "SER": "polar", "THR": "polar", "ASN": "polar", "GLN": "polar", "CYS": "polar",
    "LYS": "positive", "ARG": "positive", "HIS": "positive",
    "ASP": "negative", "GLU": "negative", "GLY": "special", "PRO": "special",
}


@dataclass(frozen=True)
class Atom:
    line: str
    record: str
    serial: int
    name: str
    resn: str
    chain: str
    resi: int
    icode: str
    x: float
    y: float
    z: float
    element: str

    @property
    def coord(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    @property
    def reskey(self) -> tuple[str, int, str]:
        return (self.chain, self.resi, self.icode)

    @property
    def is_heavy(self) -> bool:
        element = (self.element or self.name[:1]).strip().upper()
        return element != "H" and not self.name.upper().startswith("H")

    def moved(self, x: float, y: float, z: float) -> "Atom":
        line = f"{self.line[:30]}{x:8.3f}{y:8.3f}{z:8.3f}{self.line[54:]}"
        return Atom(line, self.record, self.serial, self.name, self.resn, self.chain, self.resi, self.icode, x, y, z, self.element)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ensure_dirs(root: Path | None = None) -> None:
    root = root or project_root()
    for rel in [
        "results/setup", "results/prepared", "results/hotspot_discovery",
        "results/rfdiffusion_backbones", "results/mpnn_sequences", "results/prefilter",
        "results/colabfold_fgfr2", "results/colabfold_fgfr1", "results/metrics",
        "results/ranked", "results/wetlab_packet/pymol", "logs/stages",
        "logs/designs", "logs/commands", "work",
    ]:
        (root / rel).mkdir(parents=True, exist_ok=True)


def write_json(path: str | Path, data: object) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def append_jsonl(path: str | Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"timestamp": utc_now(), **data}
    with path.open("a") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def write_csv(path: str | Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        seen: list[str] = []
        for row in rows:
            for key in row:
                if key not in seen:
                    seen.append(key)
        fieldnames = seen
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: str | Path) -> list[dict]:
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def parse_pdb_atoms(path: str | Path, include_hetatm: bool = False) -> list[Atom]:
    atoms: list[Atom] = []
    allowed = {"ATOM"}
    if include_hetatm:
        allowed.add("HETATM")
    with Path(path).open() as handle:
        for line in handle:
            record = line[:6].strip()
            if record not in allowed:
                continue
            try:
                atoms.append(Atom(
                    line=line.rstrip("\n"),
                    record=record,
                    serial=int(line[6:11]),
                    name=line[12:16].strip(),
                    resn=line[17:20].strip().upper(),
                    chain=line[21].strip() or " ",
                    resi=int(line[22:26]),
                    icode=line[26].strip(),
                    x=float(line[30:38]),
                    y=float(line[38:46]),
                    z=float(line[46:54]),
                    element=line[76:78].strip() if len(line) >= 78 else "",
                ))
            except ValueError:
                continue
    return atoms


def protein_atoms(atoms: Iterable[Atom], chain: str | None = None) -> list[Atom]:
    out = []
    for atom in atoms:
        if chain is not None and atom.chain != chain:
            continue
        if atom.resn in AA3_TO_1:
            out.append(atom)
    return out


def residues(atoms: Iterable[Atom]) -> dict[tuple[str, int, str], list[Atom]]:
    grouped: dict[tuple[str, int, str], list[Atom]] = defaultdict(list)
    for atom in atoms:
        grouped[atom.reskey].append(atom)
    return dict(grouped)


def chain_residue_counts(atoms: Iterable[Atom]) -> dict[str, int]:
    by_chain: dict[str, set[tuple[str, int, str]]] = defaultdict(set)
    for atom in protein_atoms(atoms):
        by_chain[atom.chain].add(atom.reskey)
    return {chain: len(keys) for chain, keys in by_chain.items()}


def choose_receptor_chain(atoms: Iterable[Atom], preferred: str = "A") -> str:
    counts = chain_residue_counts(atoms)
    if preferred in counts and counts[preferred] >= 50:
        return preferred
    if not counts:
        raise ValueError("No protein chains found")
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def ca_atom(res_atoms: Iterable[Atom]) -> Atom | None:
    for atom in res_atoms:
        if atom.name == "CA":
            return atom
    return None


def residue_sequence(atoms: Iterable[Atom], chain: str) -> str:
    seq = []
    for _, res_atoms in sorted(residues(protein_atoms(atoms, chain)).items(), key=lambda item: (item[0][1], item[0][2])):
        one = AA3_TO_1.get(res_atoms[0].resn)
        if one:
            seq.append(one)
    return "".join(seq)


def write_pdb(path: str | Path, atoms: Iterable[Atom]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    last_chain = None
    with path.open("w") as handle:
        for atom in atoms:
            if last_chain is not None and atom.chain != last_chain:
                handle.write("TER\n")
            handle.write(atom.line + "\n")
            last_chain = atom.chain
        handle.write("TER\nEND\n")


def find_residue(atoms: Iterable[Atom], chain: str, resi: int, expected_resn: str | None = None) -> list[Atom]:
    found = [atom for atom in atoms if atom.chain == chain and atom.resi == resi and atom.resn in AA3_TO_1]
    if not found:
        raise ValueError(f"Missing residue {chain}:{resi}")
    if expected_resn and found[0].resn != expected_resn.upper():
        raise ValueError(f"Residue {chain}:{resi} expected {expected_resn.upper()}, found {found[0].resn}")
    return found


def distance(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def min_distance(atoms_a: Iterable[Atom], atoms_b: Iterable[Atom], heavy_only: bool = True) -> float:
    aa = [a for a in atoms_a if a.is_heavy or not heavy_only]
    bb = [b for b in atoms_b if b.is_heavy or not heavy_only]
    if not aa or not bb:
        return math.inf
    return min(distance(a.coord, b.coord) for a in aa for b in bb)


def heavy_atom_contacts(target_atoms: Iterable[Atom], binder_atoms: Iterable[Atom], cutoff: float = 4.0) -> list[tuple[Atom, Atom, float]]:
    target = [a for a in target_atoms if a.is_heavy]
    binder = [a for a in binder_atoms if a.is_heavy]
    contacts = []
    for t in target:
        for b in binder:
            d = distance(t.coord, b.coord)
            if d <= cutoff:
                contacts.append((t, b, d))
    return contacts


def residue_centroid(res_atoms: Iterable[Atom]) -> tuple[float, float, float]:
    atoms = [a for a in res_atoms if a.is_heavy]
    if not atoms:
        atoms = list(res_atoms)
    n = max(1, len(atoms))
    return (sum(a.x for a in atoms) / n, sum(a.y for a in atoms) / n, sum(a.z for a in atoms) / n)


def exposure_score(res_atoms: list[Atom], all_residues: dict[tuple[str, int, str], list[Atom]], radius: float = 10.0) -> float:
    ca = ca_atom(res_atoms)
    if ca is None:
        center = residue_centroid(res_atoms)
    else:
        center = ca.coord
    neighbor_count = 0
    for other in all_residues.values():
        if other is res_atoms:
            continue
        other_ca = ca_atom(other)
        other_center = other_ca.coord if other_ca else residue_centroid(other)
        if distance(center, other_center) <= radius:
            neighbor_count += 1
    return max(0.0, min(1.0, 1.0 - neighbor_count / 26.0))


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def hydrophobic_run(seq: str) -> int:
    longest = cur = 0
    for aa in seq:
        if aa in HYDROPHOBIC:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0
    return longest


def net_charge(seq: str) -> int:
    return sum(1 for aa in seq if aa in POSITIVE) - sum(1 for aa in seq if aa in NEGATIVE)


def sequence_complexity(seq: str) -> float:
    if not seq:
        return 0.0
    return len(set(seq)) / len(seq)


def max_repeat_run(seq: str) -> int:
    longest = cur = 0
    last = None
    for aa in seq:
        if aa == last:
            cur += 1
        else:
            cur = 1
            last = aa
        longest = max(longest, cur)
    return longest


def count_motif(seq: str, motif: str) -> int:
    return sum(1 for i in range(0, max(0, len(seq) - len(motif) + 1)) if seq[i:i + len(motif)] == motif)


def assess_peptide_sequence(
    seq: str,
    *,
    min_length: int = 10,
    max_length: int = 50,
    max_hydrophobic_run: int = 5,
    max_abs_charge: int = 8,
    max_cys: int = 0,
) -> dict:
    """Conservative wet-lab peptide/binder QC before expensive structure scoring."""
    clean = "".join(seq.split()).upper()
    invalid = sorted(set(clean) - CANONICAL_AA)
    length = len(clean)
    hyd_run = hydrophobic_run(clean)
    charge = net_charge(clean)
    cys_count = clean.count("C")
    gly_frac = clean.count("G") / length if length else 0.0
    pro_frac = clean.count("P") / length if length else 0.0
    aromatic_frac = sum(clean.count(aa) for aa in "FWY") / length if length else 0.0
    charged_frac = sum(clean.count(aa) for aa in "DEKRH") / length if length else 0.0
    repeat_run = max_repeat_run(clean)
    reasons: list[str] = []
    warnings: list[str] = []

    if invalid:
        reasons.append("invalid_amino_acids")
    if length < min_length or length > max_length:
        reasons.append("length_outside_10_50")
    if cys_count > max_cys:
        reasons.append("cysteine_present")
    if hyd_run > max_hydrophobic_run:
        reasons.append("hydrophobic_run_gt_5")
    if abs(charge) > max_abs_charge:
        reasons.append("net_charge_outside_minus8_plus8")
    if repeat_run > 5:
        reasons.append("single_residue_repeat_gt_5")
    if gly_frac > 0.22:
        warnings.append("high_glycine_fraction")
    if pro_frac > 0.18:
        warnings.append("high_proline_fraction")
    if aromatic_frac > 0.25:
        warnings.append("high_aromatic_fraction")
    if charged_frac < 0.08:
        warnings.append("very_low_charged_fraction")
    if "NGT" in clean or "NGS" in clean or "NXT" in clean or "NXS" in clean:
        warnings.append("possible_n_linked_glycosylation_motif")
    if sequence_complexity(clean) < 0.12:
        reasons.append("low_sequence_complexity")

    return {
        "sequence": clean,
        "length": length,
        "hydrophobic_run": hyd_run,
        "net_charge": charge,
        "cys_count": cys_count,
        "gly_fraction": round(gly_frac, 4),
        "pro_fraction": round(pro_frac, 4),
        "aromatic_fraction": round(aromatic_frac, 4),
        "charged_fraction": round(charged_frac, 4),
        "max_repeat_run": repeat_run,
        "peptide_filter_pass": str(not reasons).lower(),
        "peptide_filter_reasons": ";".join(reasons),
        "peptide_filter_warnings": ";".join(warnings),
        "suggested_construct": "N-term His6 tag + TEV site + designed binder",
    }


def safe_design_id(value: str) -> str:
    cleaned = []
    for char in str(value):
        cleaned.append(char if char.isalnum() or char in {"_", "-", "."} else "_")
    return "".join(cleaned).strip("_") or "design"


def read_fasta(path: str | Path) -> dict[str, str]:
    records: dict[str, str] = {}
    name: str | None = None
    seq: list[str] = []
    with Path(path).open() as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if name:
                    records[name] = "".join(seq)
                name = line[1:].split()[0]
                seq = []
            else:
                seq.append(line)
    if name:
        records[name] = "".join(seq)
    return records


def write_fasta(path: str | Path, records: list[tuple[str, str]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        for header, seq in records:
            handle.write(f">{header}\n")
            for i in range(0, len(seq), 80):
                handle.write(seq[i:i + 80] + "\n")


def die(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def rel(path: Path, root: Path | None = None) -> str:
    root = root or project_root()
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def executable_exists(name: str) -> bool:
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(entry) / name
        if candidate.exists() and os.access(candidate, os.X_OK):
            return True
    return False
