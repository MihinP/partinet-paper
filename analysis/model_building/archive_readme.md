# ModelAngelo model building: picker comparison (PartiNet v2 revisions)

ModelAngelo models were built into CryoSPARC maps from different particle pickers. Each model was scored against a reference structure (Cα RMSD), against its own map (Q-score), and by ModelAngelo's own per-residue confidence.

| Folder | Protein | Reference | Maps (CryoSPARC job, GSFSC) |
|---|---|---|---|
| `aldolase/` | Rabbit aldolase A, EMPIAR-10215 | 6ALD tetramer | PartiNet P17 J618 (2.45 Å), CryoTransformer J602 (2.61 Å), CryoSegNet J594 (2.88 Å) |
| `tcda1/` | TcdA1, EMPIAR-10089 | 4O9Y bioassembly 1 (pentamer) | CryoTransformer P26 J564 (3.75 Å), CryoSegNet J549 (3.73 Å) |
| `morc2/` | MORC2 1–603 + H3K9me3 | 5OF9 dimer | CryoTransformer P27 J320 (2.68 Å, homo refine), CryoSegNet J283 (2.64 Å, NU + CTF refine) |

Start with `<protein>_modelbuilding_summary.csv` and `<protein>_modelbuilding.png`.

## Layout (each protein folder)

| Path | Contents |
|---|---|
| `<protein>_modelbuilding_summary.csv` | One row per picker: resolution, hand, completeness, RMSD (per chain and whole complex), Q-score, confidence |
| `<protein>_modelbuilding_per_residue.csv` | One row per built residue: Cα deviation, Q-score, ModelAngelo confidence and entropy score |
| `<protein>_modelbuilding.png/.pdf` | Figure: distributions by picker plus per-residue traces |
| `config.tsv`, `protein.json`, `cs_resolution.tsv` | Inputs: source CryoSPARC maps, reference settings, GSFSC from the CryoSPARC master |
| `maps/` | The hand-corrected sharpened maps the models were built into, plus `hand_check.tsv` |
| `models/<picker>/` | Raw ModelAngelo output |
| `merged/<picker>_merged.cif` | Fragments merged and renamed to the reference chains (A, B, …) |
| `metrics/` | Per-picker per-residue CSV and summary JSON |
| `reference/` | Reference structure and FASTA used |
| `scripts/` | Pipeline, Slurm wrappers |
| `logs/` | Slurm logs; `job_ids.txt` records every submission |
| `sanity/` | Metrics script run on the earlier (2025) PartiNet models, used to check the method reproduces the old RMSD. `sanity/inputs_2025/` holds those 2025 models and maps (from `RMSD_modelbuilding/`) |
| `morc2/version_test/` | Old MORC2 PartiNet map rebuilt with the current ModelAngelo (see MORC2 note below). `inputs_2025/` holds that map and the original 2025 ModelAngelo v1.0.1 build of it (956 residues) |
| `superseded/` | Attempts replaced during the work; kept for the record, not used in the results (see below) |

Top-level `tools/` holds `stage_modelbuilding_to_projects.sh` (the script that built this folder, including its exclusion list), a copy of this README, and `CRYOSPARC_API_HANDOVER.md` (needed by `cs_resolution_query.py`).

## Method

1. **Hand check.** 6ALD, 4O9Y or 5OF9 is fitted into each map and its mirror image with a global `fitmap` search. The hand with the higher correlation is used, and the run fails if the best fit is below 0.3.
2. **ModelAngelo build.** RELION 5 `relion_python_modelangelo` (ModelAngelo 1.0.12, v1.0 weights) builds into the sharpened map with the UniProt FASTA.
3. **Merge fragments.** Each ModelAngelo fragment is assigned to the nearest reference chain by Cα distance. Where two fragments claim the same residue number, the higher-confidence one is kept.
4. **RMSD.** Residues are paired with the reference by residue number, using a constant per-chain offset found automatically. Superposition uses matchmaker-style pruning (2 Å cutoff). "Pruned" is the RMSD of the kept pairs; "all" is the RMSD of every pair under the same superposition.
5. **Q-score.** Reimplementation of Pintilie et al. (2020) with mapq defaults: σ 0.6 Å, 0–2 Å shells in 0.1 Å steps, 8 points per shell. ChimeraX 1.10.1 here has no `qscore` command, so absolute values may differ slightly from mapq or Phenix.
6. **Confidence.** ModelAngelo's B-factor column; it sits close to 100 for most residues.
7. **Numbering errors** (TcdA1 and MORC2 only). Residues are flagged where Cα geometry contradicts the sequence numbering at a gap. Bonded stretches or fragments whose median deviation from their numbered positions exceeds 3 Å are also flagged. The summary reports RMSD with these residues excluded.

## Results

| Protein | Picker | Completeness | RMSD pruned / all (Å) | Mean Q |
|---|---|---|---|---|
| Aldolase | PartiNet | 91.9% | 0.44 / 0.70 | 0.74 |
| Aldolase | CryoTransformer | 93.1% | 0.43 / 0.62 | 0.74 |
| Aldolase | CryoSegNet | 86.1% | 0.63 / 0.96 | 0.66 |
| TcdA1 | CryoTransformer | 80.2% | 0.75 / 2.85 | 0.59 |
| TcdA1 | CryoSegNet | 74.9% | 0.74 / 4.15 | 0.59 |
| MORC2 | CryoTransformer | 43.9% | 0.79 / 1.50 | 0.61 |
| MORC2 | CryoSegNet | 48.5% | 0.83 / 5.79 | 0.60 |

The "all" values for TcdA1 and MORC2 are dominated by a few misnumbered stretches, some placed 40–170 Å from where their numbers belong. Use the pruned RMSD or `rmsd_complex_all_excl_register_A` for those two proteins:
- TcdA1: 0.91 Å (CryoTransformer), 0.97 Å (CryoSegNet)
- MORC2: 1.01 Å (CryoTransformer), 1.14 Å (CryoSegNet)

## Caveats

- **Map hands.** Several maps were in the mirrored hand and were flipped before building: aldolase PartiNet, TcdA1 CryoTransformer, and both MORC2 maps (see `maps/hand_check.tsv`).
- **Aldolase.** Built before the numbering-error flag existed, so it has no flag columns. The ~6 Å deviations at Met233 and PartiNet Lys230 are numbering errors at a gap, not structural differences.
- **MORC2 completeness.** About 1,050 residues are traced, but ModelAngelo's final sequence pruning keeps only about half. This comes from the maps, not the software. The old 2025 PartiNet map rebuilt with the same ModelAngelo keeps 958 residues (mean Q 0.67); see `version_test/`.
- **MORC2 refinements differ.** J320 is a homogeneous refinement; J283 is non-uniform with CTF refinement.
- **Completeness denominator.** Full FASTA length × number of chains.

## Superseded attempts (`superseded/`)

| Item | What it was | Why it was replaced |
|---|---|---|
| `aldolase/superseded/metrics_v1_matchmaker/` and `scripts/02_metrics.py.v1_matchmaker` | First aldolase metrics, which paired residues by matchmaker's gapped sequence alignment | Paired residues across chain breaks, producing false 10–19 Å deviations. Replaced by pairing on residue number. |
| `aldolase/superseded/scripts/hand_crosscorr.*` | Tried to decide map hand by correlating maps against each other | Inconclusive, because the maps are not in a common orientation. Replaced by the 600-placement `fitmap` hand check. |
| `morc2/superseded/scripts/01b_modelangelo_v101.sbatch` | Tried to rebuild the new MORC2 maps with the old ModelAngelo v1.0.1 container | Never ran: the container on `/stornext/Projects` is unreadable. Replaced by `version_test`, which rebuilds the old map with the current ModelAngelo. |

## Rerunning

Scripts call ChimeraX through `scripts/chimerax_run.sh`. That wrapper binds `/vast` writable; the module wrapper leaves `/vast/scratch` read-only on CPU nodes.
- **TcdA1 / MORC2:** `scripts/submit_all.sh` submits the whole chain (hand check → ModelAngelo → metrics → aggregate). Set `NSEARCH` to change the number of hand-check placements.
- **Aldolase:** submit the `scripts/0*.sbatch` files in order.

`cs_resolution_query.py` reads GSFSC from a live CryoSPARC master via `srun --overlap` into the master job; see `CRYOSPARC_API_HANDOVER.md` in the revisions folder.

Script paths were rewritten to this location when the folder was copied. `config.tsv` still points at the original CryoSPARC job directories.
