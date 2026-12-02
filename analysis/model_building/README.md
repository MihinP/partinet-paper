# ModelAngelo model building (SF15, SF17, SF20, model-building table)

ModelAngelo models were built into the maps from each picker's particles and compared by per-residue ModelAngelo confidence, deviation from a reference structure, and Q-score against their own map.

| Protein | Reference | Supplementary figure |
|---|---|---|
| TcdA1 (EMPIAR-10089) | 4O9Y | SF15 |
| Aldolase (EMPIAR-10215) | 6ALD | SF17 |
| MORC2–H3K9me3 | 5OF9 | SF20 |

## Run

```sh
cd analysis/model_building
Rscript scripts/aldolase_rmsd_qscore.R    # SF17  -> outputs/Aldolase_rmsd_qscore.pdf/.png + summary CSV
Rscript scripts/tcda1_rmsd_qscore.R       # SF15
Rscript scripts/morc2_rmsd_qscore.R       # SF20
Rscript scripts/modelbuilding_table.R     # table -> outputs/modelbuilding_table.html (reads the three summary CSVs)
```

The table PDF is printed from the HTML with Edge or Chrome headless; the command is at the bottom of `modelbuilding_table.R`.

## Where each row comes from

| Rows | Source | Metric |
|---|---|---|
| CryoSegNet, CryoTransformer (all proteins); PartiNet (aldolase, re-processed map P17 J618) | `data/new_pipeline/<protein>/<protein>_modelbuilding_per_residue.csv` | Cα deviation from the reference (`ca_dev_A`), Q-score, ModelAngelo confidence |
| PartiNet (TcdA1, MORC2), crYOLO, Topaz | `data/v1/` (first-version analysis) | ChimeraX per-residue RMSD (backbone RMSD for MORC2 and the TcdA1 crYOLO file), Q-score files, ModelAngelo CIF confidence |

Each heatmap row shows one chain. For the new pipeline, that's the chain with the most residues modelled. For the first-version rows, the RMSD is for the chain ChimeraX matched and the Q-score is for the chain the first-version figure used. Confidence for first-version rows is the per-residue mean over all chains.

The table defines its metrics as follows:
- **Residues modelled:** residues with an RMSD to the reference.
- **Coverage:** residues modelled divided by the reference sequence length (363, 2,516 and 603).
- **Median RMSD:** median per-residue deviation from the reference.
- **Mean Q-score** and **mean confidence:** per-residue means.

## Contents

| Path | Contents |
|---|---|
| `data/new_pipeline/<protein>/` | Revision pipeline results: per-residue CSV, per-picker summary, `metrics/` (per-picker CSV and JSON), `config.tsv` (source CryoSPARC maps), `cs_resolution.tsv` (GS-FSC) |
| `data/v1/` | First-version inputs, with their original relative paths |
| `scripts/` | Heatmap and table scripts used for the revision |
| `scripts/v1/` | First-version plotting scripts, for reference (they read paths from the original working folder) |
| `scripts/hpc/<protein>/` | Revision pipeline, run on the WEHI HPC: hand check (`00_hand_check.*`), ModelAngelo build (`01_modelangelo.sbatch`), ChimeraX RMSD and Q-score (`02_metrics.py`, `chimerax_run.sh`), aggregation and its figures (`03_aggregate_plot.py`), map resolutions (`cs_resolution_query.py`) |
| `outputs/` | Heatmaps, summary CSVs and the table |
| `outputs/pipeline_figures/` | The revision pipeline's own distribution and per-residue figures, and `modelbuilding_table_new_pipeline.csv` (its metrics for the pickers it scored, with pruned and all-pair RMSD) |
| `archive_readme.md` | Full method description of the revision pipeline (hand check, ModelAngelo build, fragment merging, RMSD, Q-score, numbering-error flags) |

The pipeline scripts in `scripts/hpc/` are copied as they were run (absolute paths, Slurm). The ModelAngelo builds, merged models and maps they read are in `modelangelo_modelbuilding/` under `/vast/projects/revisions_partinet/` on the WEHI HPC and are not included here.

## Caveats

- The two RMSD methods differ (see above). Re-scoring the first-version PartiNet, crYOLO and Topaz models with the revision pipeline would make all rows directly comparable.
- The aldolase Topaz Q-score row has 6 residues, because the first-version Q-score used chain `Aa`, a small fragment of Topaz's model.
- For TcdA1 and MORC2, a few residues in the new pipeline are misnumbered and placed far (40–170 Å) from their numbered positions. They appear as the palest colour on the RMSD scale and barely affect the median. The CSV's `register_flag` column marks them.
- The CryoSPARC resolutions in `cs_resolution.tsv` for TcdA1 CryoTransformer (J564, 3.75 Å) and MORC2 (J283 2.64 Å, J320 2.68 Å) differ from the FSC curves in `../fsc_and_particles` (3.67, 2.55 and 2.59 Å). The FSC exports may come from different refinement jobs than the maps used for model building.
