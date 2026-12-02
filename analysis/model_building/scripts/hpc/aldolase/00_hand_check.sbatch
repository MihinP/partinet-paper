#!/bin/bash
#SBATCH --job-name=ald_mb_handcheck
#SBATCH --partition=regular
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=10:00:00
#SBATCH -o /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.out
#SBATCH -e /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.err
set -euo pipefail
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase
module purge
$D/scripts/chimerax_run.sh --nogui --exit --script "$D/scripts/00_hand_check.py $D $*"
cat $D/maps/hand_check.tsv
