# Backbone selection: YOLOv7 configuration comparison (reviewer val/test gap comment)

Answers the reviewer's question: why is YOLOv7-W6 best on validation but not on test, and is there overfitting?
Evaluation only, with no retraining: the original step-1 checkpoints are re-evaluated with identical settings.
Done 2026-11-20 to 2026-11-25.

## Contents
- `runs/<cfg>/`: original step-1 runs from Spartan
  (`/data/gpfs/projects/punim2443/2025_01_02_training/final_step1_cfg`). Each has `best.pt`, `results.txt`,
  `opt.yaml` and `hyp.yaml`. The checkpoints are strip_optimizer'd, so `ckpt['model']` holds the EMA weights;
  best.pt = last.pt for every run (val mAP was still rising at epoch 99). The 5 configs are YOLOv7, X, W6, E6
  and E6E; D6 was not available.
- `data/data_local.yaml`, `data/train_sub_list.txt`: split definitions. `train_sub` is 1,563 train micrographs
  (seed 0, the same size as val). Images and labels live in
  `/vast/scratch/users/perera.m/v2_revisions_partinet/training_data/data_split_csndenoise`; `prep_data.py`
  rebuilds the symlinks.
- Scripts:
  - `common.py`: config map, model loading (step-1 cfg, non-dynamic) and test dataset groups.
  - `prep_data.py`: builds `data/` (symlinks; nothing is written into training_data).
  - `eval_backbone.py <cfg> <split>`: E1. Training-time validation settings (conf 0.001, NMS IoU 0.6, rect,
    fp16, batch 8). Saves per-image statistics to npz.
  - `bench_backbone.py <cfg>`: E3. Params, GFLOPs, forward and end-to-end throughput, and peak inference
    memory on 1× A30.
  - `run_eval.sbatch`: SLURM array 0–4, running eval on 3 splits plus the benchmark per config (about 15 min
    each on an A30).
  - `analyze.py`: reproduction check, stratified paired bootstrap (n=2000), per-dataset ranks, aggregation
    sensitivity and the full Supp Table 3 CSV.
  - `lr_schedule.py`: learning-rate schedule plot (`results/lr_schedule.pdf`), reconstructed from train_step1.py and hyp.yaml; identical for all configs.
  - `make_fig.py`: `fig_backbone` (a schematic, b val curves, c train/val/test bars, d table) and the
    standalone `supp_table3.pdf`. Test excludes 18jam15a for ALL configs. The bootstrap is cached in
    `results/fig_backbone_table.csv`; use `RECOMPUTE=1` to redo it.
- `results/`: all outputs. Key files:
  - `check_reproduction.csv`: eval val mAP matches results.txt epoch 99 to within 0.0003.
  - `fig_backbone.pdf/png`, `supp_table3.pdf/png`, `fig_backbone_table.csv`: the figure and table numbers
    (18jam15a excluded).
  - `E2_test_bootstrap.csv`, `E2_test_per_dataset_mAP50.csv`, `E2_test_per_dataset_rank.csv`,
    `E2_test_aggregation_sensitivity.csv`: these include 18jam15a.
  - `*_{train_sub,val,test}.json|npz`, `*_bench.json`: raw per-config results.
- `logs/`: SLURM outputs.

## Rerun
```
PY=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/PartiNet/partinet-env/bin/python
$PY prep_data.py                          # data symlinks
sbatch run_eval.sbatch                    # GPU, 5 tasks
sbatch -p regular -c 16 --mem=64G --wrap "$PY -u analyze.py"
sbatch -p regular -c 16 --mem=64G --wrap "RECOMPUTE=1 $PY -u make_fig.py"
```
`common.py` resolves paths relative to this folder and expects the data at `../training_data/data_split_csndenoise`;
edit `SRC_DATA` if that has moved.

## Key results (test excludes 18jam15a)
| Config | Val mAP50 | Test mAP50 [95% CI] | Train−Val | Model FPS (A30) | Train mem (GB/GPU) |
|---|---|---|---|---|---|
| YOLOv7 | 0.691 | 0.524 [0.515, 0.535] | 0.013 | 63.6 | 17.9 |
| YOLOv7-X | 0.685 | 0.509 [0.499, 0.520] | 0.013 | 43.0 | 22.9 |
| YOLOv7-W6 | 0.712 | 0.512 [0.501, 0.522] | 0.012 | 30.0 | 34.5 |
| YOLOv7-E6 | 0.665 | 0.539 [0.530, 0.548] | 0.010 | 18.7 | 51.0 |
| YOLOv7-E6E | 0.699 | 0.527 [0.518, 0.536] | 0.010 | 12.5 | 80.5 |

- No overfitting: the train−val gap is ≤0.013 for every config.
- The val→test drop (0.13–0.20) affects every config. Val is a random micrograph split of the training
  datasets; test is held-out CryoPPP datasets.
- The test ranking depends on how datasets are aggregated (E6 goes from 1st pooled to last when averaged over
  datasets). W6 is best on Urease, where E6 is worst.

## Caveats / open items
- **18jam15a:** every config scores ≈0 mAP50 (about 390 confident picks per image, 0.14% match a label), so the
  labels are suspect. It is excluded for all configs in the figure and table. Its EMPIAR ID is unconfirmed
  (10093 or 10345, each with 295 micrographs), and the labels have not been visually checked.
- Single training run per config: the CIs capture variation across test micrographs, not across seeds.
- Training memory is torch.cuda.memory_reserved, logged from the first GPU, so it is an upper bound.
- The original Supp Table 3 ranked W6 3rd/4th on test. Its protocol has not been reconciled with this one.
- Step-1 models only; the released PartiNet also includes step 2 (the router).
