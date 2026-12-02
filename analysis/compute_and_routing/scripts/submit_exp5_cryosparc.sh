#!/bin/bash
# exp5 CryoSPARC arm: PartiNet detect (denoised weight, 4 GPUs) on J83 denoised
# micrographs, then STAR export and scaled scoring once detect succeeds.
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

out="$ABLATION_ROOT/exp5_denoise_pick/cryosparc"
images="$out/images"
n=$(find -L "$images" -maxdepth 1 -type f -iname '*.mrc' | wc -l)
if [[ "$n" -ne "$N_MICS" ]]; then
  echo "expected $N_MICS MRCs in $images, found $n" >&2
  exit 1
fi

jid_det=$(submit e5_pn_cryosparc "$GPU_PARTITION" "${GPU_GRES}:4" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 \
  "$out" "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "" \
  EXPERIMENT=exp5_denoise_pick,METHOD=partinet,STAGE=detect,NGPU=4,SOURCE_USED="$images",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED")
jid_star=$(submit e5_star_cryosparc "$CPU_PARTITION" "" 8 32GB 08:00:00 \
  "$out" "$ABLATION_ROOT/scripts/partinet_star_score_cryosparc.sbatch" "$jid_det" \
  EXPERIMENT=exp5_denoise_pick)
echo "e5_pn_cryosparc=$jid_det e5_star_cryosparc=$jid_star"
