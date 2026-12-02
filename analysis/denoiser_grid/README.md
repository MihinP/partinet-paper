# Picker × denoiser grid (response to reviewers)

Every picker (PartiNet, crYOLO, Topaz) run on every denoiser output (raw, PartiNet, JANNI pretrained and trained, Topaz pretrained and trained, CryoSPARC Micrograph Denoiser) for EMPIAR-10676, scored by F1 against the reference particles. This supports the response to reviewers; it is not a figure in the paper.

| Path | Contents |
|---|---|
| `data/pick_scores.csv` | Precision, recall and F1 for each picker × denoiser combination |
| `outputs/fig6_picker_denoiser_grid.*` | F1 grid |
| `outputs/fig6a_precision_recall.*` | Precision–recall for the same runs |

Results and run notes are under "Experiment 7" in `../compute_and_routing/summary.md`.

## Scripts

The scripts are with the rest of the compute benchmarks in `../compute_and_routing/scripts/`: `submit_exp7*.sh` and `exp7_cs_watcher.sbatch` run the grid, and `plot_picker_denoiser_grid.py` draws the F1 grid. They ran on the WEHI HPC and are copied as they were run (absolute paths, Slurm).
