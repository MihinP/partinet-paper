#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=24:00:00
#SBATCH --mem=100GB
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-denoise}"
export METHOD="${METHOD:-cryolo}"
SOURCE_USED="${SOURCE_USED:-$SOURCE}"
MODEL_USED="${MODEL_USED:-$JANNI_MODEL}"
SOURCE_USED="$(resolve_mic_dir "$SOURCE_USED")"
export SOURCE_USED WEIGHT_USED="$MODEL_USED"
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED="${DEVICE_USED:-0}"

init_run

if [[ ! -s "$MODEL_USED" ]]; then
  echo "Missing JANNI model: $MODEL_USED" >&2
  echo "Run $ABLATION_ROOT/scripts/download_models.sh" >&2
  exit 1
fi

# Previous denoise runs wrote all-infinite MRCs from float16 inputs.
rm -rf "$OUTDIR/denoised" "$OUTDIR/input_float32"
mkdir -p "$OUTDIR/denoised"

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"

time_run cast_float32 \
  python3 "$ABLATION_ROOT/scripts/cast_mrc_float32.py" cast \
    --src "$SOURCE_USED" \
    --dst "$OUTDIR/input_float32" \
    --marker "$OUTDIR/denoise_source.txt"

DENOISE_SRC=$(head -n 1 "$OUTDIR/denoise_source.txt")
N_EXPECTED=$(sed -n '2p' "$OUTDIR/denoise_source.txt")
echo "denoise_src=$DENOISE_SRC n_expected=$N_EXPECTED" | tee -a "$OUTDIR/run.log"

module purge
module load "$CRYOLO_MODULE"

time_run denoise \
  janni_denoise.py denoise \
    "$DENOISE_SRC" \
    "$OUTDIR/denoised" \
    "$MODEL_USED" \
    -g "$DEVICE_USED"

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"

time_run check_finite \
  python3 "$ABLATION_ROOT/scripts/cast_mrc_float32.py" check \
    --src "$OUTDIR/denoised" \
    --n-expected "$N_EXPECTED"

if [[ "$DENOISE_SRC" == "$OUTDIR/input_float32" ]]; then
  rm -rf "$OUTDIR/input_float32"
fi
