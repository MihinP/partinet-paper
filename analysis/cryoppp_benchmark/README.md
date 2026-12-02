# CryoPPP benchmark (Table 1, SF8–SF13, map-model alignment table)

Seven CryoPPP datasets (EMPIAR-10017, 10081, 10093, 10345, 10389, 10532, 11056) processed with particles from five pickers (PartiNet, crYOLO, Topaz, CryoSegNet, CryoTransformer), three replicates each with different seeds. Each replicate runs import, Remove Duplicates, unbinned extraction, ab initio (K=2), heterogeneous refinement (K=2) and homogeneous refinement of each class in CryoSPARC. The class containing the target complex was chosen by visual inspection.

`archive_readme.md` is the full method description from the HPC archive.

## Contents

| Path | Contents |
|---|---|
| `outputs/tables/cryoPPP_v2_replicates.*` | Table 1: mean ± SD over three replicates, now with Remove Duplicates and ResLog rows. The PDF shows one decimal; exact values are in the CSV. `figures/table_csvs/table1_cryoppp_benchmark.csv` at the repo root has the table laid out as in the PDF |
| `outputs/tables/supp_mapmodel_alignment_v2.*` | Per-map rigid alignment to the EMDB map and map-model agreement (105 maps) |
| `outputs/figures/supp_cryoppp_workflow.*` | SF8: processing workflow, with the per-dataset parameter table |
| `outputs/figures/supp_maps_v2_replicates.*` | SF9: 3D maps from each picker beside the EMDB reference map |
| `outputs/figures/supp_fsc_v2_replicates.*` | SF10: GS-FSC curves, 7 datasets × 5 pickers, three replicates per panel |
| `outputs/figures/supp_euler_v2_replicates.*` | SF11: viewing-direction distributions for the median-resolution replicate |
| `outputs/figures/supp_reslog_v2_replicates.*` | SF12: ResLog, resolution against number of particles, for the 105 maps |
| `outputs/figures/supp_mapmodel_fsc_v2_replicates.*` | SF13: map-model FSC (masked) |
| `data/processing/` | Per-dataset CryoSPARC job summaries, statistics and workspace manifests; `dataset_reference.csv` maps each EMPIAR entry to its EMDB map and PDB model |
| `data/good_class_marking.csv` | Class chosen for each replicate |
| `data/v2_job_reference*.csv` | Jobs scored (`_auto` is the lower-GS-FSC choice, superseded by the visual marking) |
| `data/v2_phenix_cc_*.csv` | Map-model correlation per map and summarised; `_common_` versions are at one resolution per dataset |
| `data/reference_pair_scores.csv` | EMDB map against its reference model |

## Scripts

They ran on the WEHI HPC and are copied as they were run, so they do not run elsewhere without changes: paths are absolute (`/vast/...`), jobs are submitted with Slurm (`sbatch`), and the CryoSPARC scripts drive a CryoSPARC instance on `localhost` and need `CRYOSPARC_LICENSE_ID` set.

| Scripts | What they do |
|---|---|
| `submit_all_picks.sh`, `partinet_v2_pick.sbatch`, `cryosegnet_detect.sbatch`, `cryotransformer_detect.sbatch` | Particle picking for each picker |
| `build_dataset_v2.py`, `build_10017_v2.py`, `build_picker_chains.py`, `enqueue_picker_chains.py`, `run_*.sh` | Build and queue the CryoSPARC job chains (import → homogeneous refinement) |
| `queue_remove_duplicates.py`, `build_dedup_chains.py`, `queue_v2_reslog.py`, `build_multiclass_reslog.py` | Remove Duplicates and ResLog runs |
| `make_v2_job_reference.py`, `mark_good_class.py` | Choose the job and class scored for each replicate |
| `score_fsc.py`, `score_map_correlations.py`, `score_phenix_cc.py`, `score_mapmodel_unfiltered.py`, `common_res_cc.py`, `reference_pair_scores.py` and their `.sbatch` | GS-FSC, map-model FSC and correlation scores |
| `collect_v2_scoring.py`, `collect_v2_reslog.py` | Gather scores into `data/` |
| `make_summary_table_pdf_v2rep.py` (with `make_summary_table_pdf.py`), `make_mapmodel_supp_table.py`, `export_table_csvs.py` | Table 1, the map-model alignment table and their CSVs |
| `plot_cryoppp_workflow.py`, `plot_fsc_v2_replicates.py`, `plot_euler_v2_replicates.py`, `plot_reslog_v2_replicates.py`, `plot_map_model_fsc.py`, `map_montage/` | SF8–SF13 |
| `make_router_table_pdf.py` | SF7 (also in `../router_paths/scripts/`, set up to run there) |
| `probe_*.py`, `fix_*.py`, `verify_*.py`, `*_v1_*.py`, `delete_v1_workspaces.py` and similar | One-off checks and fixes made while running the benchmark, kept as they were run |

Earlier versions of the table scripts (`make_summary_table_pdf_v2.py`, `_dedup.py`, `_rmdup.py`) and `summarize_*.py` are kept for reference.

## Caveats

- **EMPIAR-10345:** several maps fit the EMDB map poorly (fit CC 0.50–0.70, ambiguous hand), so their map-model values are not meaningful.
- **EMPIAR-11056:** every picker's map fits with an ambiguous hand; map-model values are unreliable.
- **EMPIAR-10389:** tight-mask GS-FSC curves show a second hump at 4–6 Å for all pickers, so the GS-FSC values are suspect.
