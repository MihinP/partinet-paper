#!/bin/bash
# exp8: PartiNet router (dy) threshold sweep on the exp6 PartiNet-denoised EMPIAR-10676 micrographs.
# One detect per dy in 0.0, 0.1, ..., 1.0 (conf-thres 0.1, 1 A30 each) -> STAR at conf 0.1 -> P/R/F1 + plot.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT

EXP="$ABLATION_ROOT/exp8_dy_sweep"
DENOISED="$ABLATION_ROOT/exp6_conf_sweep/denoise/denoised"
n=$(find "$DENOISED" -maxdepth 1 -name '*.png' | wc -l)
[[ "$n" -eq "$N_MICS" ]] || { echo "expected $N_MICS PNGs in $DENOISED, found $n" >&2; exit 1; }

jids=()
for dy in $(seq -f '%.1f' 0 0.1 1.0); do
  out="$EXP/detect/dy_${dy}"
  mkdir -p "$out"
  jid=$(sbatch --parsable --job-name="e8_dy_${dy}" --partition="$GPU_PARTITION" --gres="${GPU_GRES}:1" \
    --cpus-per-task="$PARTINET_GPU_CPUS" --mem="$GPU_MEM" --time=04:00:00 --nodes=1 --ntasks=1 \
    -o "$out/%x_%j.out" -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$PARTINET_GPU_CPUS",EXPERIMENT=exp8_dy_sweep,METHOD=partinet,STAGE=detect,NGPU=1,CONF_THRES=0.1,DY_THRES="$dy",SOURCE_USED="$DENOISED",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED" \
    "$ABLATION_ROOT/scripts/partinet_detect.sbatch")
  jids+=("${jid%%;*}")
  echo "dy=$dy job=${jid%%;*}"
done
dep=$(IFS=:; echo "${jids[*]}")
jid=$(sbatch --parsable --job-name=e8_star_score --partition="$CPU_PARTITION" --cpus-per-task=8 --mem=32GB \
  --time=04:00:00 --nodes=1 --ntasks=1 --dependency="afterok:${dep}" \
  -o "$EXP/%x_%j.out" -e "$EXP/%x_%j.err" --export=ALL,ABLATION_ROOT="$ABLATION_ROOT" \
  "$ABLATION_ROOT/scripts/exp8_dy_star_score.sbatch")
echo "e8_star_score=${jid%%;*}"
