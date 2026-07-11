# Runtime Estimates

Runtime varies strongly by GPU model, CUDA/JAX setup, binder length, receptor crop
size, ColabFold settings, and whether MSAs/templates are used. Treat these as
ranges, not promises.

| RFdiffusion backbones | MPNN seq/backbone | Raw sequences | Suggested FGFR2 AF2 budget | Suggested FGFR1 budget | Likely wall time on 24 GB sequential |
|---:|---:|---:|---:|---:|---:|
| 100 | 4 | 400 | 150 | 50 | 6-12 h |
| 200 | 4 | 800 | 250 | 75-100 | 9-18 h |
| 300 | 4 | 1200 | 300 | 100 | 12-24 h |
| 400 | 4 | 1600 | 350 | 125 | 16-30 h |
| 500 | 4 | 2000 | 400 | 150 | 20-36 h |
| 1000 | 4 | 4000 | 600 | 200 | 36-72 h |
| 2000 | 4 | 8000 | 800 | 250 | 72-140 h |
| 3000 | 4 | 12000 | 1000 | 300 | 100-200 h |

For a 12-hour sprint, use 100 backbones if setup is incomplete, 200 if ready, and
300 only on a known-fast stack.

