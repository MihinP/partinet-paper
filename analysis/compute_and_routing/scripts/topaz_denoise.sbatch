#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=24:00:00
#SBATCH --mem=490GB
# Topaz denoise uses a single GPU (-d 0).
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-denoise}"
export METHOD="${METHOD:-topaz}"
SOURCE_USED="${SOURCE_USED:-$SOURCE}"
SOURCE_USED="$(resolve_mic_dir "$SOURCE_USED")"
MODEL_USED="${MODEL_USED:-$TOPAZ_PRETRAINED_DENOISE}"
export SOURCE_USED WEIGHT_USED="$MODEL_USED"
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED="${DEVICE_USED:-0}"

init_run

module purge
module load "$TOPAZ_MODULE"

n_src=$(count_mics "$SOURCE_USED")
if [[ "$n_src" -eq 0 ]]; then
  echo "No micrographs in $SOURCE_USED" >&2
  exit 1
fi
echo "n_micrographs=$n_src source=$SOURCE_USED" | tee -a "$OUTDIR/run.log"

mkdir -p "$OUTDIR/denoised"

# Topaz 0.3.11 ignores -m checkpoint paths and always runs the pretrained --arch model,
# so a trained checkpoint goes through topaz_denoise_path.py, which loads it.
denoise_cmd=(topaz denoise)
if [[ -f "$MODEL_USED" ]]; then
  denoise_cmd=("$(dirname "$(command -v topaz)")/../topaz/bin/python" -I "$ABLATION_ROOT/scripts/topaz_denoise_path.py")
fi
echo "denoise_cmd=${denoise_cmd[*]}" | tee -a "$OUTDIR/run.log"

(
  cd "$SOURCE_USED"
  time_run denoise \
    "${denoise_cmd[@]}" \
      -d "$DEVICE_USED" \
      -o "$OUTDIR/denoised" \
      -m "$MODEL_USED" \
      --patch-size "$TOPAZ_PATCH_SIZE" \
      -j 1 \
      *.mrc
)
