#!/bin/bash
#SBATCH --job-name=tcda1_mb_modelangelo
#SBATCH --partition=gpuq
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --time=36:00:00
#SBATCH -o /vast/projects/revisions_partinet/modelangelo_modelbuilding/tcda1/logs/%x_%j.out
#SBATCH -e /vast/projects/revisions_partinet/modelangelo_modelbuilding/tcda1/logs/%x_%j.err
# usage: sbatch 01_modelangelo.sbatch <picker>
set -euo pipefail
P=$1
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/tcda1
FASTA=$D/reference/rcsb_pdb_4O9Y.fasta
module purge; module load relion/5.0_CUDA12.1
export MPLCONFIGDIR=${TMPDIR:-/tmp}/mpl_$SLURM_JOB_ID
echo "picker=$P map=$D/maps/$P.mrc host=$(hostname)"; nvidia-smi -L
rm -rf "$D/models/$P"
# per-job FASTA copy: ModelAngelo writes then deletes *_only_aa.fasta beside its input,
# which races when two builds share one FASTA
FA="$D/models/.fasta_$P/$(basename "$FASTA")"
mkdir -p "$(dirname "$FA")"; cp "$FASTA" "$FA"
relion_python_modelangelo build -v "$D/maps/$P.mrc" -pf "$FA" -o "$D/models/$P"
ls -la "$D/models/$P"
