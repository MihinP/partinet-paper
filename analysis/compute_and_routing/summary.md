# Compute ablation timings

Successful runs: **32**. Failed/empty timings.json: **4**. Full dump: `timings.csv`.
Micrographs (denoise/detect): **2484**.

Topaz extract and denoise use a **single device**; experiment 1 does not sweep 2–4 GPUs for Topaz.
Main tables include only jobs with `wall_seconds > 0` and stage `rc == 0`.

## Experiment 1 — raw micrographs (GPU)

| method | GPUs | wall_s | mics/s | PartiNet detect.log mics/s | PartiNet detect.log s |
| --- | --- | --- | --- | --- | --- |
| cryolo | 1 | 3921.33 | 0.6335 |  |  |
| cryolo | 2 | 3789.42 | 0.6555 |  |  |
| cryolo | 3 | 4399.88 | 0.5646 |  |  |
| cryolo | 4 | 4304.40 | 0.5771 |  |  |
| cryosegnet | 1 | 43005.11 | 0.0578 |  |  |
| cryotransformer | 1 | 63323.74 | 0.0392 |  |  |
| partinet | 1 | 172.01 | 14.4409 | 16.9700 | 146.36 |
| partinet | 2 | 150.40 | 16.5162 | 20.8200 | 119.29 |
| partinet | 3 | 133.39 | 18.6215 | 26.7900 | 92.73 |
| partinet | 4 | 102.34 | 24.2727 | 30.4400 | 81.61 |
| topaz | 1 | 5502.18 | 0.4515 |  |  |

crYOLO does not speed up from 1 to 4 GPUs on this dataset. Topaz GPU wall time is preprocess + extract (preprocess from job 29906695; extract from 29929672 after skipping a completed `processed/`). CryoTransformer and CryoSegNet are 1 GPU only; denoising is inside detection.

## Experiment 4 — raw micrographs (CPU)

| method | CPUs | wall_s | mics/s | PartiNet detect.log mics/s | PartiNet detect.log s |
| --- | --- | --- | --- | --- | --- |
| cryolo | 8 | 8276.08 | 0.3001 |  |  |
| cryolo | 16 | 8238.10 | 0.3015 |  |  |
| cryolo | 32 | 11417.02 | 0.2176 |  |  |
| cryolo | 64 | 36742.93 | 0.0676 |  |  |
| partinet | 8 | 3613.46 | 0.6874 | 0.6900 | 3586.02 |
| partinet | 16 | 2075.10 | 1.1971 | 1.2100 | 2045.02 |
| partinet | 32 | 1267.79 | 1.9593 | 2.0000 | 1241.73 |
| partinet | 64 | 1482.40 | 1.6757 | 1.7300 | 1433.01 |

crYOLO CPU does not scale; 64 CPUs is much slower. Topaz CPU preprocess timed out at 48h on `regular` (partial downsampled mrcs: 8/16/32/64 CPUs wrote 1171/428/1101/192 of 2484).

## Experiment 2 — pretrained denoiser + pick (1 GPU, PartiNet denoise on 16 CPU)

Total = denoise + detect when both succeeded. Micrographs/s uses total wall time and the full micrograph count.

| method | denoise_s | detect_s | total_s | mics/s total | mics/s denoise | mics/s detect | PartiNet detect.log mics/s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| partinet | 8218.26 | 151.53 | 8369.80 | 0.2968 | 0.3023 | 16.3927 | 19.1900 |
| cryolo | 10865.00 | 1021.77 | 11886.78 | 0.2090 | 0.2286 | 2.4311 |  |
| topaz | 9233.72 | 4992.45 | 14226.18 | 0.1746 | 0.2690 | 0.4976 |  |

The crYOLO row above is the original run: JANNI wrote non-finite micrographs from float16 input, so crYOLO found 0 particles. Rerun on 2026-11-12 (float32 cast before denoise, re-motion-corrected micrographs from exp6): 0.94 recall, 0.15 precision, F1 0.26 (see `pick_scores.csv`). The rerun's denoise took 6222.53 s (1069.27 s cast + 5152.63 s JANNI), and detect took 1725.97 s. The table was not regenerated.
CryoTransformer and CryoSegNet are not listed above: denoising is inside detection, so there is no separate denoise_s. Their Exp1 detect wall time is the integrated denoise+pick time (see Experiment 1).

## Experiment 3 — trained denoiser + pick (PartiNet skipped)

Total = train (including Topaz even/odd prep) + denoise + detect when those stages succeeded.
JANNI/Topaz denoisers trained on 50 movies; denoise/detect run on the full micrograph set.

| method | train_s | denoise_s | detect_s | total_s | mics/s total | mics/s denoise | mics/s detect | PartiNet detect.log mics/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cryolo | 604.91 | 10861.18 | 959.11 | 12425.19 | 0.2101 | 0.2287 | 2.5899 |  |
| topaz | 4042.63 | 9636.15 | 5382.19 | 19060.97 | 0.1654 | 0.2578 | 0.4615 |  |

The crYOLO row above is the original run, which had the same float16 failure; its later retry crashed on a stale `.cbox` file. Rerun on 2026-11-12, reusing a JANNI model retrained on 50 movies sampled when 1632 of the movies were on disk: 0.32 recall, 0.17 precision, F1 0.22 (see `pick_scores.csv`); 234 micrographs had no picks. The trained JANNI output range (about -2.5 to 0.17) differs from the pretrained model's (about -6.2 to 5.0), which likely explains the lower recall of crYOLO's general model. The table was not regenerated.

**Topaz row: not a trained model.** Topaz 0.3.11 `topaz denoise -m <checkpoint>` prints the checkpoint path but builds `Denoise(args.arch)`, so the denoise above ran the pretrained unet; its picks match exp2 (F1 0.164 vs 0.164). The train/denoise timings are still valid timings of those commands. Exp5 PartiNet + Topaz is likewise pretrained. Correct trained-Topaz runs are in Experiment 7 (`scripts/topaz_denoise_path.py`).

## Experiment 7 — picker × denoiser grid (F1)

Every picker on every denoiser, scored as in `pick_scores.csv` (fig 6, `figures/fig6_picker_denoiser_grid.pdf`).
`*` = run on the re-motion-corrected J99 micrographs (the J2 micrographs were purged); others on J2.
crYOLO on denoised input uses the general model for denoised micrographs (no filter). Trained Topaz loads the retrained
checkpoint through `scripts/topaz_denoise_path.py`. CryoSPARC = Micrograph Denoiser P23 J125 (copy of J83 settings); its binned
1549×1100 output is rescaled to 5760×4092 for scoring.

| picker | raw | PartiNet | JANNI pre | JANNI trained | Topaz pre | Topaz trained | CryoSPARC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PartiNet | 0.13 | 0.48 | 0.20* | 0.30 | 0.27* | 0.02* | 0.32* |
| crYOLO | 0.28 | 0.38* | 0.26* | 0.22* | 0.29* | 0.39* | 0.51* |
| Topaz | 0.22 | 0.16* | 0.15* | 0.18* | 0.16* | 0.15* | 0.15* |

- Topaz picks saturate on every denoised input (11–12× picks per reference particle, recall ≈ 1), so its F1 barely changes.
- PartiNet on trained-Topaz output finds 3,280 particles (on 753 micrographs). The run used the same weight and settings as the
  pretrained-Topaz run; the trained denoiser shifts the intensity distribution (mean 0.07 vs −0.05, 99th pct 1.04 vs 0.69 on one
  micrograph). crYOLO improves on the same micrographs (0.29 → 0.39), so the denoised set itself is usable.
- PartiNet on CryoSPARC J125 gives F1 0.32 (619,490 picks) vs 0.45 on the purged J83 (exp5, J2 micrographs, 327,156 picks), with the
  same weight and confidence threshold (0.1). The denoiser is retrained per job, so J125 output differs from J83; the grid uses J125
  for all three pickers.
- Topaz denoiser fine-tuning never improved on its epoch-1 validation loss (~0.99); the epoch-100 checkpoint was used.

## Incomplete / failed

| experiment | method | stage | GPUs | CPUs | job | reason | path |
| --- | --- | --- | --- | --- | --- | --- | --- |
| exp4_raw_cpu | topaz | detect | 0 | 8 | 29929698 | no timed stages (timeout or killed before command finished) | exp4_raw_cpu/topaz/cpu8/timings.json |
| exp4_raw_cpu | topaz | detect | 0 | 16 | 29929699 | no timed stages (timeout or killed before command finished) | exp4_raw_cpu/topaz/cpu16/timings.json |
| exp4_raw_cpu | topaz | detect | 0 | 32 | 29929700 | no timed stages (timeout or killed before command finished) | exp4_raw_cpu/topaz/cpu32/timings.json |
| exp4_raw_cpu | topaz | detect | 0 | 64 | 29929701 | no timed stages (timeout or killed before command finished) | exp4_raw_cpu/topaz/cpu64/timings.json |

Remaining failures: Exp4 Topaz CPU on `long` still running / unfinished (earlier `regular` 48h timeouts left empty timings). crYOLO + JANNI (exp2 and exp3) has been rerun and fixed; see the notes under those experiments.

## Notes

- Wall times are summed from `stages.jsonl` in each run directory.
- PartiNet `detect.log` rate is the tool-reported throughput (excludes some startup).
- Topaz detect wall time includes `preprocess` and `extract`.
- Exp2/3 crYOLO detect used the JANNI general model on denoised MRC input.

