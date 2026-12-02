#!/bin/bash
# Generate STAR file from CryoSPARC detection labels
set -euo pipefail

source "${ABLATION_ROOT:?}/config.env"

OUTDIR="$ABLATION_ROOT/exp5_denoise_pick/cryosparc"
LABELS="$OUTDIR/run/labels"
IMAGES="/vast/scratch/users/perera.m/v2_revisions_partinet/EMPIAR_10676/CS-empiar-10676-partinet-computation/J83"
STAR_OUT="$OUTDIR/partinet_particles.star"

module purge
module load python/
source "$PARTINET_ENV"
cd "$PARTINET_REPO"

echo "Generating STAR file..."
partinet star \
  --labels "$LABELS" \
  --images "$IMAGES" \
  --output "$STAR_OUT" \
  --conf 0.1

echo "STAR file generated at $STAR_OUT"
