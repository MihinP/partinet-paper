#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
# JANNI denoiser training on the sampled movie subset (even/odd averages written by JANNI).
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-train}"
export METHOD="${METHOD:-cryolo}"
export N_MICS="${N_TRAIN_MOVIES}"
export N_ITEMS="${N_TRAIN_MOVIES}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED="${DEVICE_USED:-0}"

MOVIE_SUBSET="${MOVIE_SUBSET:-$ABLATION_ROOT/exp3_trained_denoise/cryolo/movies}"
EVEN_DIR="${EVEN_DIR:-$ABLATION_ROOT/exp3_trained_denoise/cryolo/even}"
ODD_DIR="${ODD_DIR:-$ABLATION_ROOT/exp3_trained_denoise/cryolo/odd}"
CONFIG_OUT="${CONFIG_OUT:-$OUTDIR/config_janni.json}"
WEIGHT_OUT="${WEIGHT_OUT:-$OUTDIR/janni_trained.h5}"
export WEIGHT_USED="$WEIGHT_OUT"

init_run

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
python3 "$ABLATION_ROOT/scripts/seed_janni_even_odd.py" \
  --movie-list "$ABLATION_ROOT/exp3_trained_denoise/train_movies.txt" \
  --src-even "$ABLATION_ROOT/exp3_trained_denoise/topaz/even" \
  --src-odd "$ABLATION_ROOT/exp3_trained_denoise/topaz/odd" \
  --dst-even "$EVEN_DIR" \
  --dst-odd "$ODD_DIR"

module purge
module load "$CRYOLO_MODULE"
mkdir -p "$EVEN_DIR" "$ODD_DIR" "$OUTDIR"

time_run config \
  janni_denoise.py config "$CONFIG_OUT" \
    --movie_dir "$MOVIE_SUBSET" \
    --even_dir "$EVEN_DIR" \
    --odd_dir "$ODD_DIR" \
    --saved_weights_name "$WEIGHT_OUT" \
    --nb_epoch 100

time_run train \
  janni_denoise.py train "$CONFIG_OUT" -g "$DEVICE_USED"

echo "$WEIGHT_OUT" > "$OUTDIR/model_path.txt"
