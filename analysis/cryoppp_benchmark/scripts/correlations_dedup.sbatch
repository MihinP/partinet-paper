#!/bin/bash
#SBATCH --job-name=picker_cc_dedup
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96GB
#SBATCH --time=24:00:00
#SBATCH --array=0-6
# Map-model FSC for the Remove-Duplicates 2D-route refines (dedup_job_reference.csv).
# GS-FSC-filtered alignment + phenix.mtriage only (what cryoPPP_summary_v2 needs).
set -euo pipefail
ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"
mapfile -t DATASETS < <(tail -n +2 "$ROOT/dataset_reference.csv" | cut -d, -f1)
DS="${DATASETS[$SLURM_ARRAY_TASK_ID]}"
echo "EMPIAR-$DS dedup on $(hostname)"
module purge
module load phenix
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY="$ROOT/.venv/bin/python"
OUTD="$ROOT/correlations_dedup_gsfsc"
"$PY" scripts/score_map_correlations.py --gsfsc --jobs "$ROOT/dedup_job_reference.csv" --out-dir "$OUTD" --dataset "$DS"
mkdir -p "$OUTD/fsc_out"
"$PY" scripts/score_fsc.py --csv "$OUTD/per_dataset/correlations_dedup_gsfsc_$DS.csv" --full "$OUTD/full" \
  --out-csv "$OUTD/fsc_out/correlations_fsc_dedup_$DS.csv"
echo "EMPIAR-$DS done"
