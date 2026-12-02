#!/bin/bash
#SBATCH -J cppp_maps
#SBATCH -c 4
#SBATCH --mem=24G
#SBATCH -t 1:00:00
#SBATCH -o logs/%x_%A_%a.out
#SBATCH --array=0-6
D=(10017 10081 10093 10345 10389 10532 11056)
ds=${D[$SLURM_ARRAY_TASK_ID]}
TURNS=$(python3 -c "import json;print(json.load(open('turns.json')).get('$ds',''))")
CX=/vast/scratch/users/perera.m/v2_revisions_partinet/aldolase/modelbuilding/scripts/chimerax_run.sh
cd /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/map_montage
$CX --nogui --offscreen --exit --script "render_maps.py $ds renders $TURNS"
