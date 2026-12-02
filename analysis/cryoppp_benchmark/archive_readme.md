# CryoPPP v2 replicate re-processing — archive 2026-11-24

CryoSPARC project P28 (CS-20241113-partinetcomparison), workspaces W8 10017, W9 10081, W10 10389, W11 10093,
W12 10345, W13 10532, W14 11056. 7 datasets x 5 pickers (PartiNet = current release, `partinet_v2`; crYOLO, Topaz,
CryoSegNet, CryoTransformer) x 3 replicates (different seeds). Pipeline per replicate: import -> Remove Duplicates ->
unbinned extract -> ab initio K=2 -> heterogeneous refinement K=2 -> homogeneous refinement of each class.

Class per replicate = the class containing the target complex, marked by the user by visual inspection
(`data/v2_scoring/good_class_marking.csv`; 24 of 105 differ from the lower-GS-FSC choice, kept in
`v2_job_reference_auto.csv`). Job list scored: `data/v2_scoring/v2_job_reference.csv`.

## Contents
- `table/` — cryoPPP_v2_replicates.pdf / .csv (mean ± SD, n = 3). Display: one decimal; SDs that round to 0.0 are
  shown as 0.1; exact values in the CSV. No footnotes (user request).
- `data/processing/` — per-dataset job summaries (`<ds>_v2_summary.csv`: all jobs, both classes, seeds), stats,
  workspace manifests, `dataset_reference.csv` (EMPIAR -> EMDB/PDB).
- `data/v2_scoring/` — `v2_phenix_cc_per_map.csv` (one row per map: hand, fit CC, phenix CC_mask/volume/peaks/box,
  map-EMD and map-model FSC crossings), `v2_phenix_cc_stats.csv` (mean/SD), `v2_phenix_cc_common_*` (CC at one
  resolution per dataset = worst GS-FSC of its 15 maps), `reference_pair_scores.csv` (EMDB map vs reference model),
  raw per-dataset outputs (`phenix/`, `phenix_common/`, `fsc_out/`, `aligned_per_dataset/`, `common_per_dataset/`).
- `alignments/` — each map rigid-fitted (best hand) into its EMDB map frame: `gsfsc_lowpass/` (low-passed to its
  GS-FSC, as scored), `unfiltered/` (CryoSPARC filtered map, aligned, no extra low-pass), `<ds>_mask.mrc` (scoring masks).
- `fsc_curves/` — per map long-format CSV (curve, freq_invA, res_A, fsc): CryoSPARC GS-FSC nomask/loose/tight/
  corrected, map vs EMDB, map vs model masked/unmasked (phenix.mtriage). `index.csv` lists them. `fsc_curves_raw/` npz.
- `references/` — EMDB maps and PDB models (6cvm_fitted.cif = 6CVM rigid-refitted into EMD-2824).
- `scripts/` — all scripts (scoring: v2_scoring.sbatch, score_map_correlations.py, score_phenix_cc.py, score_fsc.py,
  collect_v2_scoring.py, common_res_cc.py/.sbatch, reference_pair_scores.py/.sbatch; table:
  make_summary_table_pdf_v2rep.py; class choice: make_v2_job_reference.py, mark_good_class.py).

## Caveats
- 10345: marked PartiNet r1–r3, CryoSegNet r1–r2, CryoTransformer r1, r3 maps fit the EMDB map poorly (fit CC
  0.50–0.70, ambiguous hand) -> their map-model values are not meaningful.
- 11056: every picker map fits with an ambiguous hand; map-model values unreliable.
- 10389: tight-mask GS-FSC curves show a 4–6 Å second hump for all pickers; GS-FSC values there are suspect.

Not archived (regenerable intermediates on scratch): phenix/mtriage work dirs (v2_scoring/phenix_cc, fsc, phenix_cc_common,
reference_pair), common-resolution low-passed maps (v2_scoring/common), dry run, aligned maps of the 20 superseded auto-choice jobs.

## Addendum 2026-11-25
- figures/: supp_fsc_v2_replicates (GS-FSC, 7x5, 3 replicates per panel), supp_mapmodel_fsc_v2_replicates
  (map-model FSC, masked), supp_euler_v2_replicates (viewing directions, median-GS-FSC replicate, own frame).
- table/supp_mapmodel_alignment_v2.{pdf,csv}: per map (105) rigid alignment to the EMDB map (hand, hand ΔCC,
  rotation angle/axis/ZYZ Euler, shift, rotation centre, fit CC) and map-model agreement (phenix CC_mask/volume/
  peaks/box at GS-FSC and at the dataset common resolution, mtriage FSC 0.5/0.143; CSV also has the unfiltered
  half-map-average FSC). Transform moving -> EMDB: p = c + t + R·M·(x − c), M = diag(−1,1,1) if hand flipped.
- alignments/unfiltered_halfavg/: (half_A + half_B)/2 of each refine, same pose, on the EMDB grid (truly unfiltered;
  note alignments/unfiltered/ = CryoSPARC filtered volume_map re-posed).
- unfiltered_mapmodel/: per_dataset CSVs (filtered vs unfiltered map-model FSC), poses/*.json, curves/*.npz.
- 10345_tworound/: PartiNet two-round ab initio analysis (maps.csv, pairs.csv, components.csv, scoring).
- data/v2_scoring/euler_median_replicates.csv, v1_deletion_plan.csv; scripts/ refreshed.
- 2026-11-27: table/cryoPPP_v2_replicates.{pdf,csv} updated with a Remove Duplicates min. separation row (45/50/90/30/80/35/30 Å); v2_reslog_manifest.csv (ResLog J1648-J1752 on the 105 good-class refines).
- 2026-11-27: reslog/ = the 105 ResLog jobs (CryoSPARC tables, FSC curves per subset, plots) + v2_reslog_per_map.csv / v2_reslog_stats.csv (B-factor fits, resolution at max and dataset-common N; scripts/collect_v2_reslog.py).
- 2026-11-27: main table + ResLog rows (tight mask: fitted resolution at N=10,000 particles and B-factor, mean ± SD; 10017 CryoSegNet and 10389 PartiNet/crYOLO/CryoSegNet stop at 6.6-9.7k so their 10k value is a short extrapolation); ResLog intercept columns; figures/supp_reslog_v2_replicates.
- 2026-11-27: figures/supp_cryoppp_workflow.{pdf,png,svg} (processing workflow + per-dataset parameter table; parameters read from job.json).
- 2026-11-30: figures/supp_maps_v2_replicates.{pdf,png,svg} (map montage: 7 datasets x EMDB reference + 5 pickers, median-GS-FSC replicate, aligned gsfsc_lowpass maps, contour = model molecular volume) and map_montage/ (render_maps.py, build_montage.py, render.sbatch, turns.json, renders/, logs/, README.md).
