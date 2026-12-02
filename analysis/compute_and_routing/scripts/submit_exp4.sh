#!/bin/bash
# Submit experiment 4: raw micrographs. PartiNet/crYOLO on regular; Topaz CPU on long.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT

mem_for_cpus() {
  case "$1" in
    8) echo 64GB ;;
    16) echo 100GB ;;
    32) echo 160GB ;;
    64) echo 250GB ;;
    *) echo 100GB ;;
  esac
}

time_for_cpus() {
  # regular MaxTime is 2 days
  echo 48:00:00
}

submit_cpu() {
  local name="$1"
  local n="$2"
  local out="$3"
  local script="$4"
  local part="$5"
  local time="$6"
  shift 6
  local mem
  mem=$(mem_for_cpus "$n")
  mkdir -p "$out"
  sbatch \
    --job-name="$name" \
    --partition="$part" \
    --cpus-per-task="$n" \
    --mem="$mem" \
    --time="$time" \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NGPU=0,NCPU="$n",EXPERIMENT=exp4_raw_cpu,"$@" \
    "$script"
}

echo "=== exp4 raw CPU ==="

for n in 8 16 32 64; do
  submit_cpu "e4_pn_c${n}" "$n" \
    "$ABLATION_ROOT/exp4_raw_cpu/partinet/cpu${n}" \
    "$ABLATION_ROOT/scripts/partinet_detect.sbatch" \
    "$CPU_PARTITION" "$(time_for_cpus "$n")" \
    METHOD=partinet,STAGE=detect,SOURCE_USED="$SOURCE",WEIGHT_USED="$PARTINET_WEIGHT_RAW"
done

for n in 8 16 32 64; do
  submit_cpu "e4_cy_c${n}" "$n" \
    "$ABLATION_ROOT/exp4_raw_cpu/cryolo/cpu${n}" \
    "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" \
    "$CPU_PARTITION" "$(time_for_cpus "$n")" \
    METHOD=cryolo,STAGE=detect,SOURCE_USED="$SOURCE",CONF_USED="$CRYOLO_CONF_RAW",WEIGHT_USED="$CRYOLO_MODEL_RAW",CRYOLO_OTF=1
done

for n in 8 16 32 64; do
  submit_cpu "e4_tz_c${n}" "$n" \
    "$ABLATION_ROOT/exp4_raw_cpu/topaz/cpu${n}" \
    "$ABLATION_ROOT/scripts/topaz_pick.sbatch" \
    "$LONG_PARTITION" 14-00:00:00 \
    METHOD=topaz,STAGE=detect,SOURCE_USED="$SOURCE"
done

echo "exp4 submitted"
