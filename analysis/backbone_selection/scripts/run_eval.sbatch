#!/bin/bash
#SBATCH --job-name=bb_eval
#SBATCH --partition=gpuq
#SBATCH --gres=gpu:A30:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=0-02:00:00
#SBATCH --array=0-4
#SBATCH --output=/vast/scratch/users/perera.m/v2_revisions_partinet/backbone_selection/logs/%x_%A_%a.out
# E1 (eval on train_sub/val/test) + E3 (bench) for one backbone per array task.
# Smoke: sbatch --array=2 --export=ALL,SPLITS=val,NOBENCH=1 run_eval.sbatch   (2 = yolov7-w6)
set -euo pipefail
cd /vast/scratch/users/perera.m/v2_revisions_partinet/backbone_selection
PY=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/PartiNet/partinet-env/bin/python
CFGS=(yolov7 yolov7x yolov7-w6 yolov7-e6 yolov7-e6e)
CFG=${CFGS[$SLURM_ARRAY_TASK_ID]}
nvidia-smi -L
for S in ${SPLITS:-val test train_sub}; do
  $PY eval_backbone.py "$CFG" "$S"
done
[[ -n "${NOBENCH:-}" ]] || $PY bench_backbone.py "$CFG"
