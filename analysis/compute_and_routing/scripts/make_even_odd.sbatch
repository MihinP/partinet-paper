#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=64GB
# Even/odd half-sums for Topaz denoiser training. Counted as train prep.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-even_odd}"
export METHOD="${METHOD:-topaz}"
export N_MICS="${N_TRAIN_MOVIES}"
export N_ITEMS="${N_TRAIN_MOVIES}"
export NGPU=0
export NCPU="${NCPU:-16}"
export DEVICE_USED=cpu

LIST="${LIST:-$ABLATION_ROOT/exp3_trained_denoise/train_movies.txt}"
EVEN_DIR="${EVEN_DIR:-$ABLATION_ROOT/exp3_trained_denoise/topaz/even}"
ODD_DIR="${ODD_DIR:-$ABLATION_ROOT/exp3_trained_denoise/topaz/odd}"

init_run

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"

mkdir -p "$EVEN_DIR" "$ODD_DIR"

time_run even_odd \
  python3 "$ABLATION_ROOT/scripts/make_even_odd.py" \
    --list "$LIST" \
    --gain "$GAIN" \
    --even-dir "$EVEN_DIR" \
    --odd-dir "$ODD_DIR" \
    --pixel-a "$PIXEL_A"
