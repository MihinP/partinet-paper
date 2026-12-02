#!/bin/bash
# Submit experiment 2: pretrained denoisers, then 1-GPU picking.
# PartiNet heuristic denoise is 16 CPUs (not an AI denoiser).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
EXP=exp2_pretrained_denoise
BASE="$ABLATION_ROOT/$EXP"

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
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$ncpu",EXPERIMENT="$EXP","$@" \
    "$script")
  echo "${jid%%;*}"
}

echo "=== exp2 pretrained denoise + 1 GPU pick ==="

pn_denoise_out="$BASE/partinet/denoise"
pn_detect_out="$BASE/partinet/detect"
jid_pn_denoise=$(submit e2_pn_denoise "$CPU_PARTITION" "" 16 100GB 48:00:00 \
  "$pn_denoise_out" "$ABLATION_ROOT/scripts/partinet_denoise.sbatch" "" \
  METHOD=partinet,STAGE=denoise,NGPU=0,SOURCE_USED="$SOURCE")
jid_pn_det=$(submit e2_pn_det "$GPU_PARTITION" "${GPU_GRES}:1" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 \
  "$pn_detect_out" "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "$jid_pn_denoise" \
  METHOD=partinet,STAGE=detect,NGPU=1,SOURCE_USED="$pn_denoise_out/denoised",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED")
echo "PartiNet denoise=$jid_pn_denoise detect=$jid_pn_det"

cy_denoise_out="$BASE/cryolo/janni"
cy_detect_out="$BASE/cryolo/detect"
jid_cy_denoise=$(submit e2_janni "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_denoise_out" "$ABLATION_ROOT/scripts/janni_denoise.sbatch" "" \
  METHOD=cryolo,STAGE=denoise,NGPU=1,SOURCE_USED="$SOURCE",MODEL_USED="$JANNI_MODEL",DEVICE_USED=0)
jid_cy_det=$(submit e2_cy_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_detect_out" "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "$jid_cy_denoise" \
  METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$cy_denoise_out/denoised",CONF_USED="$CRYOLO_CONF_JANNI",WEIGHT_USED="$CRYOLO_MODEL_JANNI",CRYOLO_OTF=0)
echo "crYOLO JANNI=$jid_cy_denoise detect=$jid_cy_det"

tz_denoise_out="$BASE/topaz/denoise"
tz_detect_out="$BASE/topaz/detect"
jid_tz_denoise=$(submit e2_tz_denoise "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" 490GB 24:00:00 \
  "$tz_denoise_out" "$ABLATION_ROOT/scripts/topaz_denoise.sbatch" "" \
  METHOD=topaz,STAGE=denoise,NGPU=1,SOURCE_USED="$SOURCE",MODEL_USED="$TOPAZ_PRETRAINED_DENOISE",DEVICE_USED=0)
jid_tz_det=$(submit e2_tz_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$tz_detect_out" "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "$jid_tz_denoise" \
  METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$tz_denoise_out/denoised")
echo "Topaz denoise=$jid_tz_denoise detect=$jid_tz_det"

echo "exp2 submitted"
