#!/bin/bash
#SBATCH --job-name=picker_cc
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96GB
#SBATCH --time=24:00:00
#SBATCH --array=0-6
# Align, correlate and FSC-score every picker map for one EMPIAR dataset.
# Array index selects the dataset row in dataset_reference.csv.
set -euo pipefail

ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"

mapfile -t DATASETS < <(tail -n +2 "$ROOT/dataset_reference.csv" | cut -d, -f1)
DS="${DATASETS[$SLURM_ARRAY_TASK_ID]}"
echo "EMPIAR-$DS on $(hostname) with $SLURM_CPUS_PER_TASK CPUs"

module purge
module load phenix

export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY="$ROOT/.venv/bin/python"

FLOOR_CSV="$ROOT/correlations/per_dataset/correlations_$DS.csv"
GSFSC_CSV="$ROOT/correlations_gsfsc/per_dataset/correlations_gsfsc_$DS.csv"
OUT="$ROOT/correlations_out/per_dataset"
mkdir -p "$OUT"

"$PY" scripts/score_map_correlations.py --dataset "$DS"
"$PY" scripts/score_map_correlations.py --gsfsc --dataset "$DS"

"$PY" scripts/score_phenix_cc.py \
  --csv "$FLOOR_CSV" --aligned "$ROOT/correlations" \
  --out-csv "$OUT/correlations_phenix_$DS.csv" --work-dir "$ROOT/phenix_cc_v2"
"$PY" scripts/score_phenix_cc.py \
  --csv "$GSFSC_CSV" --aligned "$ROOT/correlations_gsfsc" \
  --out-csv "$OUT/correlations_phenix_gsfsc_$DS.csv" --work-dir "$ROOT/phenix_cc_gsfsc_v2"

"$PY" scripts/score_fsc.py \
  --csv "$GSFSC_CSV" --full "$ROOT/correlations_gsfsc/full" \
  --out-csv "$OUT/correlations_fsc_$DS.csv"

echo "EMPIAR-$DS done"
