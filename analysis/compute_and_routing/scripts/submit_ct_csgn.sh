#!/bin/bash
# 1-GPU CryoTransformer and CryoSegNet picks. Does not resubmit PartiNet/crYOLO/Topaz.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT

submit() {
  local name="$1" out="$2" script="$3"
  shift 3
  mkdir -p "$out"
  local jid
  jid=$(sbatch --parsable \
    --job-name="$name" \
    --partition="$GPU_PARTITION" \
    --gres="${GPU_GRES}:1" \
    --cpus-per-task="$GPU_CPUS_DEFAULT" \
    --mem="$GPU_MEM" \
    --time=48:00:00 \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$GPU_CPUS_DEFAULT",NGPU=1,EXPERIMENT=exp1_raw_gpu,"$@" \
    "$script")
  echo "${jid%%;*}"
}

echo "=== CryoTransformer 1 GPU (integrated denoise) ==="
jid_ct=$(submit e1_ct_g1 \
  "$ABLATION_ROOT/exp1_raw_gpu/cryotransformer/gpu1" \
  "$ABLATION_ROOT/scripts/cryotransformer_detect.sbatch" \
  METHOD=cryotransformer,STAGE=detect,SOURCE_USED="$SOURCE_FLOAT32")
echo "e1_ct_g1=$jid_ct"

echo "=== CryoSegNet 1 GPU (integrated denoise) ==="
jid_cs=$(submit e1_csgn_g1 \
  "$ABLATION_ROOT/exp1_raw_gpu/cryosegnet/gpu1" \
  "$ABLATION_ROOT/scripts/cryosegnet_detect.sbatch" \
  METHOD=cryosegnet,STAGE=detect,SOURCE_USED="$SOURCE_FLOAT32")
echo "e1_csgn_g1=$jid_cs"

echo "submitted"
echo "After they finish: python3 $ABLATION_ROOT/scripts/summarize_timings.py && python3 $ABLATION_ROOT/scripts/plot_timings.py"
