#!/bin/bash
#SBATCH --job-name=ald_mb_modelangelo
#SBATCH --partition=gpuq
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH -o /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.out
#SBATCH -e /vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase/logs/%x_%j.err
# usage: sbatch 01_modelangelo.sbatch <picker>
set -euo pipefail
P=$1
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/aldolase
FASTA=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/RMSD_modelbuilding/aldolase/rcsb_pdb_6ALD.fasta
module purge; module load relion/5.0_CUDA12.1
export MPLCONFIGDIR=${TMPDIR:-/tmp}/mpl_$SLURM_JOB_ID
echo "picker=$P map=$D/maps/$P.mrc host=$(hostname)"; nvidia-smi -L
rm -rf "$D/models/$P"
relion_python_modelangelo build -v "$D/maps/$P.mrc" -pf "$FASTA" -o "$D/models/$P"
ls -la "$D/models/$P"
