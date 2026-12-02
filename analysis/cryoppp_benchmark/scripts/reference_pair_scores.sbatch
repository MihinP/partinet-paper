#!/bin/bash
#SBATCH --job-name=v2_refpair
#SBATCH --partition=regular
#SBATCH --cpus-per-task=4
#SBATCH --mem=64GB
#SBATCH --time=04:00:00
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%j.out
# Reference ceiling (EMDB map vs reference model): mtriage FSC 0.143 + map_model_cc at the common resolution.
set -euo pipefail
cd /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
module purge
module load phenix
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python scripts/reference_pair_scores.py
