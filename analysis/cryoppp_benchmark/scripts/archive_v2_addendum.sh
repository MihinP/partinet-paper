#!/bin/bash
#SBATCH -J v2_archive_add
#SBATCH -p regular
#SBATCH -c 2
#SBATCH --mem 4G
#SBATCH -t 4:00:00
#SBATCH -o logs/v2_archive_add_%j.log
# Addendum to cryoppp_v2_replicates_20261124 (2026-11-25): montage figures, per-map map-model supp table,
# unfiltered (half-map average) map-model FSC rerun, Euler data, 10345 two-round analysis, updated scripts.
set -euo pipefail
cd /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
A=/vast/projects/revisions_partinet/cryoppp_v2_replicates_20261124
mkdir -p $A/figures $A/table $A/data/v2_scoring $A/alignments/unfiltered_halfavg $A/unfiltered_mapmodel $A/10345_tworound
cp -p figures/supp_fsc_v2_replicates.{pdf,png} figures/supp_mapmodel_fsc_v2_replicates.{pdf,png} \
      figures/supp_euler_v2_replicates.{pdf,png} $A/figures/
cp -p supp_mapmodel_alignment_v2.{pdf,csv} $A/table/
cp -p v2_scoring/euler_median_replicates.csv v2_scoring/*.csv $A/data/v2_scoring/
rsync -a v2_scoring/unfiltered/maps/ $A/alignments/unfiltered_halfavg/
rsync -a v2_scoring/unfiltered/{per_dataset,poses,curves} $A/unfiltered_mapmodel/
rsync -a v2_scoring/10345_tworound/ $A/10345_tworound/
rsync -a --exclude __pycache__ scripts/ $A/scripts/
du -sh $A; find $A -type f | wc -l
