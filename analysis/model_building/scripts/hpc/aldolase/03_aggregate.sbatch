#!/bin/bash
#SBATCH --job-name=ald_mb_aggregate
#SBATCH --partition=regular
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=01:00:00
#SBATCH -o /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.out
#SBATCH -e /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.err
set -euo pipefail
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase
/stornext/System/data/software/rhel/9/base/structbio/relion/envs/5.0/bin/python -I $D/scripts/03_aggregate_plot.py $D
