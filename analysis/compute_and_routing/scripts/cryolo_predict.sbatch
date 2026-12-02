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

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-cryolo}"
SOURCE_USED="${SOURCE_USED:-$SOURCE}"
CONF_USED="${CONF_USED:-$CRYOLO_CONF_RAW}"
WEIGHT_USED="${WEIGHT_USED:-$CRYOLO_MODEL_RAW}"
SOURCE_USED="$(resolve_mic_dir "$SOURCE_USED")"
export SOURCE_USED WEIGHT_USED
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-0}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"

init_run

if [[ ! -s "$WEIGHT_USED" ]]; then
  echo "Missing crYOLO weights: $WEIGHT_USED" >&2
  echo "Run $ABLATION_ROOT/scripts/download_models.sh" >&2
  exit 1
fi

module purge
module load "$CRYOLO_MODULE"

# A partial .cbox left by an earlier run makes crYOLO fail with "Star file not provided or corrupted".
rm -rf "$OUTDIR/boxfiles"
mkdir -p "$OUTDIR/boxfiles"

gpu_args=()
if [[ "${NGPU:-0}" -gt 0 ]]; then
  # shellcheck disable=SC2207
  gpu_args=(-g $(gpu_id_spaces "$NGPU"))
  DEVICE_USED=$(gpu_id_spaces "$NGPU")
else
  gpu_args=(-g -1)
  DEVICE_USED="-1"
fi
export DEVICE_USED

otf_args=()
if [[ "${CRYOLO_OTF:-0}" == "1" ]]; then
  otf_args=(--otf)
fi

time_run detect \
  cryolo_predict.py \
    -c "$CONF_USED" \
    -w "$WEIGHT_USED" \
    -i "$SOURCE_USED" \
    -o "$OUTDIR/boxfiles" \
    -t "$CRYOLO_THRESHOLD" \
    -nc "$NCPU" \
    "${gpu_args[@]}" \
    "${otf_args[@]}"
