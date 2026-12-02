# YOLOv7 backbone selection (SF3, SF4, ST3)

Compares the five YOLOv7 configurations (YOLOv7, X, W6, E6, E6E) used as PartiNet's step-1 backbone, to answer whether the validation–test gap reflects overfitting. The original step-1 checkpoints were re-evaluated with identical settings on a training subset (1,563 micrographs), the validation set and the held-out test set; no models were retrained.

`archive_readme.md` is the full method description from the HPC archive.

## Key results (test excludes 18jam15a)

| Config | Val mAP50 | Test mAP50 [95% CI] | Train−Val | Model FPS (A30) | Train mem (GB/GPU) |
|---|---|---|---|---|---|
| YOLOv7 | 0.691 | 0.524 [0.515, 0.535] | 0.013 | 63.6 | 17.9 |
| YOLOv7-X | 0.685 | 0.509 [0.499, 0.520] | 0.013 | 43.0 | 22.9 |
| YOLOv7-W6 | 0.712 | 0.512 [0.501, 0.522] | 0.012 | 30.0 | 34.5 |
| YOLOv7-E6 | 0.665 | 0.539 [0.530, 0.548] | 0.010 | 18.7 | 51.0 |
| YOLOv7-E6E | 0.699 | 0.527 [0.518, 0.536] | 0.010 | 12.5 | 80.5 |

The train−val gap is at most 0.013 for every configuration, so there is no overfitting. The val→test drop (0.13–0.20) affects every configuration, because validation is a random micrograph split of the training datasets while test is held-out CryoPPP datasets.

## Contents

| Path | Contents |
|---|---|
| `outputs/lr_schedule.*` | SF3: learning-rate schedule over the 100 training epochs |
| `outputs/fig_backbone.*` | SF4 |
| `outputs/supp_table3.*` | ST3 |
| `data/fig_backbone_table.csv`, `data/supp_table3.csv` | Numbers in SF4 and ST3 |
| `data/E1_metrics_long.csv`, `data/training_curves.csv` | Per-split metrics and validation curves |
| `data/E2_test_*.csv` | Bootstrap, per-dataset mAP50 and ranks, aggregation sensitivity (these include 18jam15a) |
| `data/check_reproduction.csv` | Re-evaluated validation mAP against the training logs (agree within 0.0003) |
| `data/<config>_{train_sub,val,test,bench}.json` | Raw per-configuration results and benchmarks |

## Scripts

| Script | What it does |
|---|---|
| `common.py` | Shared paths, configuration list and dataset split |
| `prep_data.py` | Builds the train-subset, validation and test sets |
| `eval_backbone.py`, `run_eval.sbatch` | Evaluates each configuration (mAP50) |
| `bench_backbone.py` | Speed and memory benchmarks |
| `analyze.py` | Bootstrap intervals, ranks and aggregation checks (`data/E2_test_*.csv`) |
| `make_fig.py` | SF4 and ST3 |
| `lr_schedule.py` | SF3 |

They ran on the WEHI HPC and are copied as they were run (absolute paths, Slurm).

## Caveats

- 18jam15a scores about 0 mAP50 for every configuration, so its labels are suspect; it is excluded from SF4 and ST3 for all configurations.
- One training run per configuration: the confidence intervals capture variation across test micrographs, not across training seeds.
- Training memory is `torch.cuda.memory_reserved` from the first GPU, so it is an upper bound.
- YOLOv7-D6 was not available.
