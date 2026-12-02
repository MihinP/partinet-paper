#!/bin/bash
#SBATCH --job-name=picker_fsc
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64GB
#SBATCH --time=12:00:00
#SBATCH --array=0-6
# Rerun only the FSC step for one EMPIAR dataset (after correlations_dataset.sbatch).
set -euo pipefail

ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"

mapfile -t DATASETS < <(tail -n +2 "$ROOT/dataset_reference.csv" | cut -d, -f1)
DS="${DATASETS[$SLURM_ARRAY_TASK_ID]}"
echo "EMPIAR-$DS FSC on $(hostname)"

module purge
module load phenix

export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

rm -rf "$ROOT"/fsc/"${DS}"_*
mkdir -p "$ROOT/correlations_out/per_dataset"
"$ROOT/.venv/bin/python" scripts/score_fsc.py \
  --csv "$ROOT/correlations_gsfsc/per_dataset/correlations_gsfsc_$DS.csv" \
  --full "$ROOT/correlations_gsfsc/full" \
  --out-csv "$ROOT/correlations_out/per_dataset/correlations_fsc_$DS.csv"
echo "EMPIAR-$DS done"
