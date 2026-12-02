#!/bin/bash
# Resubmit remaining Topaz failures only. Does not repeat finished PartiNet/crYOLO/JANNI jobs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT

submit() {
  local name="$1" part="$2" gres="$3" ncpu="$4" mem="$5" time="$6" out="$7" script="$8" dep="$9"
  shift 9
  mkdir -p "$out"
  extra=()
  if [[ -n "$gres" ]]; then
    extra+=(--gres="$gres")
  fi
  if [[ -n "$dep" ]]; then
    extra+=(--dependency="afterok:${dep}")
  fi
  local jid
  jid=$(sbatch --parsable \
    --job-name="$name" \
    --partition="$part" \
    --cpus-per-task="$ncpu" \
    --mem="$mem" \
    --time="$time" \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    "${extra[@]}" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$ncpu","$@" \
    "$script")
  echo "${jid%%;*}"
}

echo "=== wipe partial Topaz denoise output (fresh 2484-mic timings) ==="
rm -rf "$ABLATION_ROOT/exp2_pretrained_denoise/topaz/denoise/denoised"
rm -rf "$ABLATION_ROOT/exp3_trained_denoise/topaz/denoise/denoised"

echo "=== wipe partial exp4 Topaz CPU preprocess ==="
for n in 8 16 32 64; do
  rm -rf "$ABLATION_ROOT/exp4_raw_cpu/topaz/cpu${n}/processed"
done

echo "=== exp2 Topaz pretrained denoise + pick ==="
jid_tz_dn=$(submit e2_tz_denoise "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" 490GB 24:00:00 \
  "$ABLATION_ROOT/exp2_pretrained_denoise/topaz/denoise" \
  "$ABLATION_ROOT/scripts/topaz_denoise.sbatch" "" \
  EXPERIMENT=exp2_pretrained_denoise,METHOD=topaz,STAGE=denoise,NGPU=1,SOURCE_USED="$SOURCE",MODEL_USED="$TOPAZ_PRETRAINED_DENOISE",DEVICE_USED=0)
jid_tz_det=$(submit e2_tz_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$ABLATION_ROOT/exp2_pretrained_denoise/topaz/detect" \
  "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "$jid_tz_dn" \
  EXPERIMENT=exp2_pretrained_denoise,METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$ABLATION_ROOT/exp2_pretrained_denoise/topaz/denoise/denoised")
echo "e2_tz_denoise=$jid_tz_dn detect=$jid_tz_det"

echo "=== exp3 Topaz trained denoise + pick ==="
tz_train="$ABLATION_ROOT/exp3_trained_denoise/topaz/train"
tz_dn="$ABLATION_ROOT/exp3_trained_denoise/topaz/denoise"
tz_det="$ABLATION_ROOT/exp3_trained_denoise/topaz/detect"
MODEL=$(cat "$tz_train/model_path.txt")
jid_tdn=$(submit e3_tz_dn "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" 490GB 24:00:00 \
  "$tz_dn" "$ABLATION_ROOT/scripts/topaz_denoise.sbatch" "" \
  EXPERIMENT=exp3_trained_denoise,METHOD=topaz,STAGE=denoise,NGPU=1,SOURCE_USED="$SOURCE",MODEL_USED="$MODEL",DEVICE_USED=0)
jid_tdet=$(submit e3_tz_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$tz_det" "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "$jid_tdn" \
  EXPERIMENT=exp3_trained_denoise,METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$tz_dn/denoised")
echo "e3_tz_dn=$jid_tdn detect=$jid_tdet"

echo "=== exp4 Topaz CPU sweep on long (14 days) ==="
mem_for_cpus() {
  case "$1" in
    8) echo 64GB ;;
    16) echo 100GB ;;
    32) echo 160GB ;;
    64) echo 250GB ;;
  esac
}
for n in 8 16 32 64; do
  out="$ABLATION_ROOT/exp4_raw_cpu/topaz/cpu${n}"
  mem=$(mem_for_cpus "$n")
  submit "e4_tz_c${n}" "$LONG_PARTITION" "" "$n" "$mem" 14-00:00:00 \
    "$out" "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "" \
    EXPERIMENT=exp4_raw_cpu,METHOD=topaz,STAGE=detect,NGPU=0,SOURCE_USED="$SOURCE"
done

echo "reruns submitted"
echo "After they finish: python3 $ABLATION_ROOT/scripts/summarize_timings.py"
