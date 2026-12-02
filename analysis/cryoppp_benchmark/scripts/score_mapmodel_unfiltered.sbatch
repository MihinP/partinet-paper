#!/bin/bash
#SBATCH --job-name=v2_unfilt
#SBATCH --partition=regular
#SBATCH --cpus-per-task=8
#SBATCH --mem=96GB
#SBATCH --time=12:00:00
#SBATCH --array=0-6
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%A_%a.out
# Map-model FSC on unfiltered (half-map average) aligned maps. Overrides: JOBS=<csv> OUT=<dir>
set -euo pipefail
ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"
DS_LIST=(10017 10081 10093 10532 11056 10345 10389)
DS="${DS_LIST[$SLURM_ARRAY_TASK_ID]}"
module purge; module load phenix
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python scripts/score_mapmodel_unfiltered.py --dataset "$DS" \
  --jobs "${JOBS:-$ROOT/v2_scoring/v2_job_reference.csv}" --out "${OUT:-$ROOT/v2_scoring/unfiltered}"
