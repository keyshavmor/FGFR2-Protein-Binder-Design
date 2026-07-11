load results/prepared/fgfr2_1djs_receptor_chainA_clean.pdb, FGFR2
hide everything
show cartoon, FGFR2
color slate, FGFR2
select manual_hotspots, chain A and resi 166+169+284
show sticks, manual_hotspots
color magenta, manual_hotspots
label manual_hotspots and name CA, "%s%s" % (resn,resi)
zoom manual_hotspots, 15
