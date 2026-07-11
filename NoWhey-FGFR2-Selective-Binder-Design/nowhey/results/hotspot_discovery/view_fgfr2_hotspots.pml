load results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb, FGFR2
hide everything
show cartoon, FGFR2
show surface, FGFR2
set transparency, 0.45, FGFR2
color slate, FGFR2

select manual_hotspots, chain A and resi 166+169+284
show sticks, manual_hotspots
color magenta, manual_hotspots
label manual_hotspots and name CA, "%s%s" % (resn,resi)

select discovered_hotspots, chain A and resi 285+252+251
show sticks, discovered_hotspots
color cyan, discovered_hotspots

zoom manual_hotspots, 15
