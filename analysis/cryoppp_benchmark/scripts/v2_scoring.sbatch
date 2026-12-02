#!/bin/bash
#SBATCH --job-name=v2_scoring
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96GB
#SBATCH --time=12:00:00
#SBATCH --array=0-4
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%A_%a.out
# Phenix map-model CC + FSC for the CryoPPP v2 best-class refines (3 replicates per picker), at each map's GS-FSC.
# All 7 datasets (10345, 10389 = array 5,6). Jobs from scripts/make_v2_job_reference.py. Overrides (dry run):
#   JOBS=<jobs csv> OUTROOT=<dir> sbatch --array=0 scripts/v2_scoring.sbatch
set -euo pipefail
ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"
DS_LIST=(10017 10081 10093 10532 11056 10345 10389)   # 10345, 10389 added later: --array=5,6
DS="${DS_LIST[$SLURM_ARRAY_TASK_ID]}"
S="${OUTROOT:-$ROOT/v2_scoring}"
JOBS="${JOBS:-$ROOT/v2_scoring/v2_job_reference.csv}"
echo "EMPIAR-$DS v2 scoring on $(hostname), jobs $JOBS -> $S"
module purge
module load phenix
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY="$ROOT/.venv/bin/python"
mkdir -p "$S/phenix" "$S/fsc_out"

"$PY" scripts/score_map_correlations.py --gsfsc --jobs "$JOBS" --out-dir "$S/aligned" --dataset "$DS"
ALIGNED_CSV="$S/aligned/per_dataset/aligned_$DS.csv"
"$PY" scripts/score_phenix_cc.py --csv "$ALIGNED_CSV" --aligned "$S/aligned" \
  --work-dir "$S/phenix_cc" --out-csv "$S/phenix/phenix_cc_$DS.csv"
"$PY" scripts/score_fsc.py --csv "$ALIGNED_CSV" --full "$S/aligned/full" --work "$S/fsc" \
  --curves-dir "$S/fsc_curves_raw" --out-csv "$S/fsc_out/fsc_$DS.csv"
echo "EMPIAR-$DS done"
