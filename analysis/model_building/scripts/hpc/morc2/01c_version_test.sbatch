#!/bin/bash
#SBATCH --job-name=morc2_mb_vtest
#SBATCH --partition=gpuq
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=06:00:00
#SBATCH -o /vast/projects/revisions_partinet/modelangelo_modelbuilding/morc2/logs/%x_%j.out
#SBATCH -e /vast/projects/revisions_partinet/modelangelo_modelbuilding/morc2/logs/%x_%j.err
# Version test: OLD PartiNet_sharp.mrc (956 res with ModelAngelo v1.0.1, Feb 2026) rebuilt with RELION ModelAngelo 1.0.12.
set -euo pipefail
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/morc2
MAP=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/MORC2_603_H3k9me3_20231006/model_angelo/maps/PartiNet_sharp.mrc
module purge; module load relion/5.0_CUDA12.1
OUT=$D/version_test/OldPartiNet_ma1012; rm -rf "$OUT"; mkdir -p $D/version_test/.fasta
FA=$D/version_test/.fasta/MORC_1-603.fasta; cp $D/reference/MORC_1-603.fasta "$FA"
relion_python_modelangelo build -v "$MAP" -pf "$FA" -o "$OUT"
for f in "$OUT/OldPartiNet_ma1012.cif" "$OUT/OldPartiNet_ma1012_raw.cif"; do
  echo "$(basename $f): $(awk '$1=="ATOM" && $4=="CA"' "$f" | wc -l) CA"; done
