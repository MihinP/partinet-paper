#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=24:00:00
#SBATCH --mem=100GB
# Topaz picking: preprocess + extract, timed together as detect.
# Topaz uses a single device (-d 0 or -d -1). It does not scale across GPUs.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-topaz}"
SOURCE_USED="${SOURCE_USED:-$SOURCE}"
SOURCE_USED="$(resolve_mic_dir "$SOURCE_USED")"
export SOURCE_USED
# SCALE_USED: downsampling factor; lower it for input that is already binned (CryoSPARC denoiser output).
SCALE_USED="${SCALE_USED:-$TOPAZ_SCALE}"
echo "scale=$SCALE_USED" | tee -a "$OUTDIR/run.log"
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-0}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"

init_run

module purge
module load "$TOPAZ_MODULE"
which topaz

if [[ "${NGPU:-0}" -gt 0 ]]; then
  DEVICE_USED=0
else
  DEVICE_USED=-1
fi
export DEVICE_USED

export OMP_NUM_THREADS="$NCPU"
export MKL_NUM_THREADS="$NCPU"

n_src=$(count_mics "$SOURCE_USED")
if [[ "$n_src" -eq 0 ]]; then
  echo "No micrographs in $SOURCE_USED" >&2
  exit 1
fi
echo "n_micrographs=$n_src source=$SOURCE_USED" | tee -a "$OUTDIR/run.log"

proc="$OUTDIR/processed"
mkdir -p "$proc"
n_proc=$(find -L "$proc" -maxdepth 1 -type f -iname '*.mrc' | wc -l)

if [[ "$n_proc" -ge "$n_src" ]]; then
  echo "Skipping preprocess: $n_proc mrcs already in $proc" | tee -a "$OUTDIR/run.log"
else
  (
    cd "$SOURCE_USED"
    time_run preprocess \
      topaz preprocess \
        -v \
        -s "$SCALE_USED" \
        -d "$DEVICE_USED" \
        -t "$NCPU" \
        -j "$NCPU" \
        -o "$proc" \
        *.mrc
  )
fi

(
  cd "$proc"
  time_run extract \
    topaz extract \
      -r "$TOPAZ_RADIUS" \
      -x "$SCALE_USED" \
      -d "$DEVICE_USED" \
      --num-workers "$NCPU" \
      -j "$NCPU" \
      -o "$OUTDIR/predicted_particles.txt" \
      *.mrc
)
