#!/bin/bash
#SBATCH --job-name=ald_mb_metrics
#SBATCH --partition=regular
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH -o /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.out
#SBATCH -e /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.err
# usage: sbatch 02_metrics.sbatch <picker> [model_cif map entropy_cif out_prefix]   (defaults = this pipeline)
set -euo pipefail
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase
P=$1
MODEL=${2:-$D/models/$P/$P.cif}
MAP=${3:-$D/maps/$P.mrc}
ENT=${4:-$D/models/$P/entropy_scores/$P.cif}
OUT=${5:-$D/metrics/$P}
module purge
$D/scripts/chimerax_run.sh --nogui --exit --script "$D/scripts/02_metrics.py $D $P $MODEL $MAP $ENT $OUT"
grep -q . "${OUT}_per_residue.csv"
[ "$OUT" = "$D/metrics/$P" ] && mv "${OUT}_merged.cif" "$D/merged/${P}_merged.cif" || true
