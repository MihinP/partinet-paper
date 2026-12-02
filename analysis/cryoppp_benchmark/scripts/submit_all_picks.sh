#!/bin/bash
# Submit CryoSegNet + CryoTransformer picks for all cryoppp comparison datasets.
# Usage: scripts/submit_all_picks.sh [AFTEROK_JOBID]
#   AFTEROK_JOBID  optional Slurm job (e.g. copy_micrographs) that must succeed first
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT="$ROOT"
DEP="${1:-}"

# dataset:n_mics
DATASETS=(
  "10017:84"
  "10081:300"
  "10093:300"
  "10345:300"
  "10389A:164"
  "10389B:136"
  "10532:300"
  "11056:305"
)

submit_one() {
  local method="$1" dataset="$2" n_mics="$3"
  local out script name
  out="$ROOT/picks/${method}/${dataset}"
  mkdir -p "$out"
  if [[ "$method" == "cryosegnet" ]]; then
    script="$ROOT/scripts/cryosegnet_detect.sbatch"
    name="csgn_${dataset}"
  else
    script="$ROOT/scripts/cryotransformer_detect.sbatch"
    name="ct_${dataset}"
  fi
  local dep_args=()
  [[ -n "$DEP" ]] && dep_args=(--dependency="afterok:$DEP")
  local jid
  jid=$(sbatch --parsable "${dep_args[@]}" \
    --job-name="$name" \
    --partition="$GPU_PARTITION" \
    --gres="${GPU_GRES}:1" \
    --cpus-per-task="$GPU_CPUS_DEFAULT" \
    --mem="$GPU_MEM" \
    --time="${GPU_TIME:-06:00:00}" \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ROOT",OUTDIR="$out",DATASET="$dataset",N_MICS="$n_mics",METHOD="$method",STAGE=detect,NCPU="$GPU_CPUS_DEFAULT",NGPU=1 \
    "$script")
  echo "${method}/${dataset}=${jid%%;*}"
}

echo "=== submitting CryoSegNet + CryoTransformer picks ${DEP:+(afterok:$DEP)} ==="
for entry in "${DATASETS[@]}"; do
  dataset="${entry%%:*}"
  n_mics="${entry##*:}"
  submit_one cryosegnet "$dataset" "$n_mics"
  submit_one cryotransformer "$dataset" "$n_mics"
done
echo "submitted 16 jobs"
echo "Monitor: squeue -u \$USER"
echo "Stars: $ROOT/picks/cryosegnet/<DS>/star_files/<DS>.star"
echo "       $ROOT/picks/cryotransformer/<DS>/<DS>.star"
