#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_utils import ensure_dirs, project_root


def main() -> None:
    parser = argparse.ArgumentParser(description="Create PyMOL hotspot and alignment visualization scripts.")
    parser.add_argument("--root", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else project_root()
    ensure_dirs(root)
    recs = {"expanded_hotspots": ["A166", "A169", "A284"]}
    rec_path = root / "results/hotspot_discovery/recommended_hotspots.json"
    if rec_path.exists():
        recs = json.loads(rec_path.read_text())
    expanded = recs.get("expanded_hotspots", ["A166", "A169", "A284"])
    discovered = "+".join(h[1:] for h in expanded if h not in {"A166", "A169", "A284"})

    (root / "results/hotspot_discovery/view_fgfr2_hotspots.pml").write_text(
        """load results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb, FGFR2
hide everything
show cartoon, FGFR2
show surface, FGFR2
set transparency, 0.45, FGFR2
color slate, FGFR2

select manual_hotspots, chain A and resi 166+169+284
show sticks, manual_hotspots
color magenta, manual_hotspots
label manual_hotspots and name CA, "%s%s" % (resn,resi)
"""
        + (f"\nselect discovered_hotspots, chain A and resi {discovered}\nshow sticks, discovered_hotspots\ncolor cyan, discovered_hotspots\n" if discovered else "")
        + "\nzoom manual_hotspots, 15\n"
    )
    (root / "results/hotspot_discovery/view_fgfr2_vs_fgfr1_alignment.pml").write_text(
        """load results/hotspot_discovery/fgfr2_fgfr1_aligned.pdb, aligned
hide everything
show cartoon, aligned
color slate, chain A
select manual_hotspots, chain A and resi 166+169+284
show sticks, manual_hotspots
color magenta, manual_hotspots
zoom manual_hotspots, 18
"""
    )
    pymol_dir = root / "results/wetlab_packet/pymol"
    pymol_dir.mkdir(parents=True, exist_ok=True)
    (pymol_dir / "view_all_top50.pml").write_text(
        """# Generated after top-50 packet creation. Re-run scripts/19_make_top50_packet.py
# to populate per-design top_001.pml ... top_050.pml scripts.
"""
    )
    (root / "results/wetlab_packet/view_top50_candidates.pml").write_text("run results/wetlab_packet/pymol/view_all_top50.pml\n")
    print("wrote PyMOL visualization scripts")


if __name__ == "__main__":
    main()

