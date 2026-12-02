#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32GB
#SBATCH --time=08:00:00
#SBATCH --partition=regular
# STAR export for CryoSPARC exp5, then append precision/recall/F1 with coordinate scaling.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"

OUTDIR="$ABLATION_ROOT/exp5_denoise_pick/cryosparc"
LABELS="$OUTDIR/run/labels"
IMAGES="$OUTDIR/images"
STAR_OUT="$OUTDIR/partinet_particles.star"
RUN_NAME="partinet_cryosparc_gpu4"

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cd "$PARTINET_REPO"

echo "Generating STAR file..."
partinet star \
  --labels "$LABELS" \
  --images "$IMAGES" \
  --output "$STAR_OUT" \
  --conf 0.1

echo "Scoring with coordinate scaling..."
python3 "$ABLATION_ROOT/scripts/score_cryosparc_scaled.py" "$STAR_OUT" "$RUN_NAME"
