#!/bin/bash
# Submit experiment 1: raw micrographs, GPU sweep. Does not wait.
# Topaz is 1 GPU only (no multi-GPU extract/denoise).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT

submit_gpu() {
  local name="$1"
  local n="$2"
  local ncpu="$3"
  local out="$4"
  local script="$5"
  shift 5
  mkdir -p "$out"
  sbatch \
    --job-name="$name" \
    --partition="$GPU_PARTITION" \
    --gres="${GPU_GRES}:${n}" \
    --cpus-per-task="$ncpu" \
    --mem="$GPU_MEM" \
    --time=24:00:00 \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NGPU="$n",NCPU="$ncpu",EXPERIMENT=exp1_raw_gpu,"$@" \
    "$script"
}

echo "=== exp1 raw GPU ==="
echo "NOTE: Topaz does not use more than 1 GPU; only gpu1 is submitted."

for n in 1 2 3 4; do
  submit_gpu "e1_pn_g${n}" "$n" "$PARTINET_GPU_CPUS" \
    "$ABLATION_ROOT/exp1_raw_gpu/partinet/gpu${n}" \
    "$ABLATION_ROOT/scripts/partinet_detect.sbatch" \
    METHOD=partinet,STAGE=detect,SOURCE_USED="$SOURCE",WEIGHT_USED="$PARTINET_WEIGHT_RAW"
done

for n in 1 2 3 4; do
  submit_gpu "e1_cy_g${n}" "$n" "$GPU_CPUS_DEFAULT" \
    "$ABLATION_ROOT/exp1_raw_gpu/cryolo/gpu${n}" \
    "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" \
    METHOD=cryolo,STAGE=detect,SOURCE_USED="$SOURCE",CONF_USED="$CRYOLO_CONF_RAW",WEIGHT_USED="$CRYOLO_MODEL_RAW",CRYOLO_OTF=1
done

submit_gpu "e1_tz_g1" 1 "$GPU_CPUS_DEFAULT" \
  "$ABLATION_ROOT/exp1_raw_gpu/topaz/gpu1" \
  "$ABLATION_ROOT/scripts/topaz_pick.sbatch" \
  METHOD=topaz,STAGE=detect,SOURCE_USED="$SOURCE"

echo "exp1 submitted"
