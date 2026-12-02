#!/bin/bash
#SBATCH --job-name=softmask_10389
#SBATCH --partition=regular
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=0-01:00:00
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%j.out
cd /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
.venv/bin/python -I scripts/make_softmask.py && echo SOFTMASK_DONE
