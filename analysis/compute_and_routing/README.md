# Compute benchmarks and router analysis (Fig 2, SF5, SF6)

Benchmarks on EMPIAR-10676 (2,484 micrographs) comparing PartiNet, crYOLO, Topaz, CryoSegNet and CryoTransformer, and an analysis of what PartiNet's adaptive router responds to.

- **Fig 2a and SF5:** prismPYP real-space UMAP of the micrographs, coloured by cluster, router score (raw-trained and denoised-trained models), defocus, reference particle number and motion.
- **Fig 2b–d:** detection throughput on one A30 GPU, scaling over 1–4 GPUs, and end-to-end wall time split into training, denoising and detection.
- **Fig 2e–g:** precision–recall of every picker and denoiser, the confidence-threshold sweep, and 2D classes at each threshold.
- **SF6 (experiment 8):** sweep of PartiNet's router threshold (dy, 0.0–1.0) at confidence 0.1 on the denoised micrographs, with easy/hard counts. The best F1 is 0.620, at dy 0 (`outputs/fig_dy_sweep_precision_recall.*`, `data/exp8_dy_scores.csv`).

`summary.md` has the timing tables for every experiment, including failed runs and reruns.

## Contents

| Path | Contents |
|---|---|
| `data/timings.csv` | Wall time per experiment, method, stage and GPU/CPU count |
| `data/pick_scores*.csv` | Precision, recall and F1 of picks against the reference particles |
| `data/exp6_*.csv` | Confidence-threshold sweep and 2D class counts (experiment 6); `exp6_conf_scores_r250_flipfix.csv` is the corrected sweep |
| `data/exp8_dy_scores.csv` | Router-threshold sweep (experiment 8, SF6) |
| `outputs/` | Figures: GPU and CPU scaling, pipeline timings, speed-up, precision–recall, UMAP/router panels, the confidence sweep and 2D classes. `fig_reviewer_computation.*` is Fig 2 and `reviewer_panels/` holds its panels a)–g) separately. `fig6a_precision_recall_flipfix.*` is the precision–recall sweep redrawn from the corrected scores (best F1 0.613 at confidence > 0.10) |

## Scripts

They ran on the WEHI HPC and are copied as they were run, so they do not run elsewhere without changes: paths are absolute (`/vast/...`), jobs are submitted with Slurm (`sbatch`), and the CryoSPARC steps (`cs_denoiser.py`, `exp6_cs.py`) need a running CryoSPARC instance and `CRYOSPARC_LICENSE_ID` set. The same folder covers `../denoiser_grid` (experiment 7).

| Scripts | What they do |
|---|---|
| `submit_exp1.sh` … `submit_exp8_dy.sh`, `submit_*.sh`, `*.sbatch`, `common.sh` | Submit each experiment: picking, training and denoising jobs for every method, with timing |
| `write_timings.py`, `summarize_timings.py`, `plot_timings.py` | Wall-time table (`data/timings.csv`), `summary.md` tables, Fig 2b–d |
| `score_picks.py`, `rescore_runs.py`, `rescore_cryolo_janni.py`, `score_cryosparc_scaled.py` | Precision, recall and F1 against the reference particles (`data/pick_scores*.csv`) |
| `plot_pick_scores.py`, `plot_pr_panels.py`, `plot_fig6a_flipfix.py` | Precision–recall figures, Fig 2e |
| `exp6_*.py`, `plot_exp6*.py` | Confidence-threshold sweep and its 2D classes, Fig 2f–g |
| `exp8_score_dy.py`, `plot_exp8_dy_pr.py` | Router-threshold sweep, SF6 |
| `fig_umap_router.py`, `fig1c_umap_row.py`, `fig_umap_supp.py` | UMAP and router-score panels, Fig 2a and SF5 |
| `fig_reviewer_computation.py`, `panel_export.py` | Assembles Fig 2 and exports its panels to `outputs/reviewer_panels/` |
| `plot_picker_denoiser_grid.py`, `merge_ct_csgn_shards.py`, `make_even_odd.*`, `seed_janni_even_odd.py` | Experiment 7 (denoiser grid) and its inputs |
| `png_to_mrc.py`, `cast_mrc_float32.py`, `topaz_denoise_path.py`, `sample_train_movies.py`, `exp5_sample_mics.py`, `download_models.sh`, `setup_ct_csgn_venvs.sh` | Format conversion, sampling and setup |

## Caveats

- Pick scores computed before 2026-11-16 had the reference y-axis flipped. `pick_scores_unflipped_20261116.csv` is kept only because the precision–recall figure (`fig5a_precision_recall`) takes the PartiNet raw, CryoTransformer and CryoSegNet rows from it. `pick_scores_fig5a.csv` holds the rows that figure uses.
- `fig_reviewer_computation` (Fig 2) was regenerated on 2026-11-27. Panel f) uses the corrected experiment 6 scores. In panel e), only PartiNet + PartiNet denoise moved to the corrected point (confidence > 0.10: precision 0.480, recall 0.849); its other points are still the earlier values from `pick_scores_unflipped_20261116.csv`.
- Topaz extract and denoise run on a single device, so Topaz is not swept over 2–4 GPUs.
