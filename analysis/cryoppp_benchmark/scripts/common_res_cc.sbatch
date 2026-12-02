#!/bin/bash
#SBATCH --job-name=v2_cc_common
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64GB
#SBATCH --time=06:00:00
#SBATCH --array=0-4
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%A_%a.out
# phenix map_model_cc for the v2 maps at a common resolution per dataset (worst GS-FSC of its 15 maps).
# Reuses v2_scoring/aligned/full (run v2_scoring.sbatch first). Then: common_res_cc.py stats
set -euo pipefail
ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"
DS_LIST=(10017 10081 10093 10532 11056 10345 10389)   # 10345, 10389 added later: --array=5,6
DS="${DS_LIST[$SLURM_ARRAY_TASK_ID]}"
S="$ROOT/v2_scoring"
module purge
module load phenix
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY="$ROOT/.venv/bin/python"
mkdir -p "$S/phenix_common"
"$PY" scripts/common_res_cc.py prep --dataset "$DS"
"$PY" scripts/score_phenix_cc.py --csv "$S/common/per_dataset/common_$DS.csv" --aligned "$S/common" \
  --work-dir "$S/phenix_cc_common" --out-csv "$S/phenix_common/phenix_cc_common_$DS.csv"
echo "EMPIAR-$DS done"
