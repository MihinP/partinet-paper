# PartiNet paper: figures, data and analysis scripts

Figures, source data and analysis scripts for:

> Perera M, Tan W, Yang E, *et al.* **PartiNet is a dynamic adaptive neural network for high-performance particle picking in cryo-electron microscopy.** bioRxiv (2026). doi:[10.64898/2026.01.23.700950](https://doi.org/10.64898/2026.01.23.700950)

This repository matches the revised manuscript (revision 1). PartiNet itself is released separately; this repository holds only what is needed to see, check and regenerate the figures and tables in the paper.

## Layout

```
figures/
  main/                    Figures 1–6 and Table 1, as submitted
  supplementary/           Supplementary figures, as submitted
  supplementary_tables/    Supplementary tables produced as figures
analysis/
  <analysis>/
    data/                  Input data (CSV/TSV/TXT exports, per-residue tables, model files)
    scripts/               Analysis and plotting scripts
    outputs/               Plots and tables the scripts produce
    README.md              What the analysis is, which figure it feeds, how to run it
```

## Where each figure comes from

| Item | Final figure | Analysis folder | Status in revision |
|---|---|---|---|
| Fig 1 | `figures/main/fig1_architecture.pdf` | none (schematic) | unchanged |
| Fig 2 | `figures/main/fig2_routing_and_compute.pdf` | `compute_and_routing` | new |
| Table 1 | `figures/main/table1_cryoppp_benchmark.pdf` | `cryoppp_benchmark` | revised: 5 pickers × 3 replicates |
| Fig 3 | `figures/main/fig3_tcda1_aldolase.pdf` | `picking_speed` (a), `fsc_and_particles` (FSC and particle-count panels) | revised: 5 pickers |
| Fig 4 | `figures/main/fig4_morc2.pdf` | `picking_speed` (a), `fsc_and_particles` (c) | revised: 5 pickers |
| Fig 5 | `figures/main/fig5_ankyrin1.pdf` | `picking_speed` (a), `ankyrin1` | unchanged |
| Fig 6 | `figures/main/fig6_mlacd.pdf` | `picking_speed` (a), `mlacd` | unchanged |

Supplementary numbers follow the revised SI of 1 December 2026. File names start with the number (`sf07_…`), so the files sort in SI order.

| SI item | File in `figures/supplementary/` | Analysis folder | Status |
|---|---|---|---|
| SF1 | `sf01_denoiser_comparison.png` | none | unchanged (PNG only: the PDF is 74 MB) |
| SF2 | `sf02_augmentation.pdf` | none | unchanged |
| SF3 | `sf03_learning_rate_schedule.pdf` | `backbone_selection` | new |
| SF4 | `sf04_yolov7_backbone_selection.pdf` | `backbone_selection` | revised |
| SF5 | `sf05_router_score_vs_micrograph_parameters.pdf` | `compute_and_routing` | new |
| SF6 | `sf06_router_threshold_sweep.pdf` | `compute_and_routing` | new |
| SF7 | `sf07_router_easy_hard_paths.pdf` | `router_paths` | new |
| SF8 | `sf08_cryoppp_workflow.pdf` | `cryoppp_benchmark` | revised |
| SF9 | `sf09_cryoppp_maps.pdf` | `cryoppp_benchmark` | new |
| SF10 | `sf10_cryoppp_gsfsc.pdf` | `cryoppp_benchmark` | revised: 5 pickers × 3 replicates |
| SF11 | `sf11_cryoppp_euler.pdf` | `cryoppp_benchmark` | revised |
| SF12 | `sf12_cryoppp_reslog.pdf` | `cryoppp_benchmark` | new |
| SF13 | `sf13_cryoppp_mapmodel_fsc.pdf` | `cryoppp_benchmark` | new |
| SF14 | `sf14_tcda1_workflow.pdf` | `workflow_figures` | revised: 5 pickers |
| SF15 | `sf15_tcda1_modelangelo.pdf` | `model_building` | revised: 5 pickers |
| SF16 | `sf16_aldolase_workflow.pdf` | `workflow_figures` | revised: 5 pickers |
| SF17 | `sf17_aldolase_modelangelo.pdf` | `model_building` | revised: 5 pickers |
| SF18 | `sf18_morc2_spr.pdf` | `morc2_spr` | unchanged |
| SF19 | `sf19_morc2_workflow.pdf` | `workflow_figures` | revised: 5 pickers |
| SF20 | `sf20_morc2_modelangelo.pdf` | `model_building` | revised: 5 pickers |
| SF21 | `sf21_morc2_model_density_fit.png` | none | new (PNG only) |
| SF22 | `sf22_ankyrin1_workflow.pdf` | none | unchanged |
| SF23 | `sf23_mlacd_workflow.pdf` | none | unchanged |
| SF24 | `sf24_partinet_training.pdf` | none | unchanged |

| SI table | File in `figures/supplementary_tables/` | Analysis folder |
|---|---|---|
| ST1, ST2 | text tables in the SI (datasets, augmentations) | none |
| ST3 | `st3_yolov7_configurations.pdf` | `backbone_selection` |
| ST4, ST5 | MORC2 data collection and refinement statistics; ModelAngelo model-building parameters (text tables in the SI) | none |
| not numbered in the SI | `cryoppp_mapmodel_alignment.pdf` | `cryoppp_benchmark` |
| not numbered in the SI | `modelbuilding_summary.pdf` | `model_building` |

`figures/table_csvs/` has the values of Table 1, SF7 and the map-model alignment table as CSV, laid out as in the PDFs.

`analysis/denoiser_grid` (picker × denoiser grid on EMPIAR-10676) supports the response to reviewers and is not a figure in the paper.

## Running the scripts

The R scripts were run with R 4.5.1. Each script runs from its analysis folder:

```sh
cd analysis/fsc_and_particles
Rscript scripts/tcda1_fsc.R          # writes outputs/tcda1_fsc.pdf and .png
```

R packages used: `readr`, `dplyr`, `tidyr`, `ggplot2`, `showtext`, `paletteer`, `ggsci`, `viridis`, `patchwork`, `scales`, `tidyverse`; the Ankyrin-1 box-size plot also uses `ggExtra`, `cowplot`, `ggdensity` and `ggtext`. `showtext` downloads the Roboto font from Google Fonts on first use.

Scripts carried over unchanged from the first version (picking speed, Ankyrin-1, MlaCD, SPR) draw to the active graphics device instead of saving files. Run them in RStudio, or wrap them in `pdf(...)`/`dev.off()`.

The revision analyses (`compute_and_routing`, `denoiser_grid`, `cryoppp_benchmark`, `backbone_selection`, `model_building/scripts/hpc`, `workflow_figures`) ran on the WEHI HPC. Their Python, shell and Slurm scripts are included as they were run, including one-off checks and fixes. They use absolute cluster paths, Slurm, CryoSPARC (with `CRYOSPARC_LICENSE_ID` set) or ChimeraX, so they document the analysis rather than run elsewhere as they are. Each analysis README lists which script makes which figure. The exception is `router_paths`, whose script reads and writes inside its folder.

## Data availability

| Repository | Accession | Contents |
|---|---|---|
| EMDB | EMD-68600 | MORC2–H3K9me3 map (PartiNet) |
| PDB | 22QM | MORC2–H3K9me3 model |
| EMPIAR | EMPIAR-13226 | MORC2 raw micrographs and PartiNet, Topaz and crYOLO coordinates |
| Hugging Face | doi:[10.57967/hf/7618](https://doi.org/10.57967/hf/7618) | All other maps (full and half maps, masks, FSC XML) |

Public datasets analysed: CryoPPP (EMPIAR-10017, 10081, 10093, 10345, 10389, 10532, 11056), EMPIAR-10089 (TcdA1), EMPIAR-10215 (aldolase), EMPIAR-10676 (compute and routing benchmarks), EMPIAR-11043 (Ankyrin-1/Band 3) and EMPIAR-12531 (MlaCD).

## Known limitations

- **Fig 5c input not included.** The per-pick box-size and confidence table for EMPIAR-11043 (`yolo_box_data_box.csv`, 2.1 GB) is too large for GitHub. `analysis/ankyrin1/scripts/ankyrin_box_confidence.R` expects it at `analysis/ankyrin1/data/yolo_box_data_box.csv`.
- **Mixed model-building methods.** In SF15, SF17, SF20 and the model-building table, CryoSegNet, CryoTransformer and the re-processed aldolase PartiNet map were scored with the revision pipeline (Cα deviation). The other entries use the first-version ChimeraX per-residue RMSD. See `analysis/model_building/README.md`.
- **Pick scores in Fig 2e.** Pick scores computed before 2026-11-16 had the reference y-axis flipped. Fig 2f uses corrected scores. In Fig 2e only the PartiNet + PartiNet-denoise point is corrected; the other points are still the earlier values. See `analysis/compute_and_routing/README.md`.
- **Backbone test set.** The 18jam15a test dataset is excluded from SF4 and ST3 for every configuration, because its labels are suspect.
- **HPC scripts depend on the cluster.** The revision scripts are included but read and write absolute paths on the WEHI HPC; the CryoSPARC projects, ModelAngelo builds and maps they use are not in this repository.
