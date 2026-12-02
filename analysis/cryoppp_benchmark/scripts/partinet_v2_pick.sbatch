#!/bin/sh
#SBATCH --job-name=partinet_v2
#SBATCH --ntasks=4
#SBATCH --partition=gpuq
#SBATCH --cpus-per-task=16
#SBATCH --mem=100GB
#SBATCH --nodes=1
#SBATCH --time=0-24:00:00
#SBATCH --gres=gpu:4
#SBATCH --constraint=A30
# PartiNet re-pick of one CryoPPP micrograph set (current PartiNet, y-flip fixed in 8ab9ecf):
# denoise -> detect -> star (conf 0.1). Same commands/flags as PartiNet/pipeline_partinet.sh.
# Usage: sbatch --export=ALL,SET=<10017|10081|...|10389A|10389B> scripts/partinet_v2_pick.sbatch
set -e
: "${SET:?set SET}"
LAB=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m
REPO=$LAB/PartiNet
WEIGHT=$LAB/model_weights/PartiNet/denoised_micrographs_v2.pt
SOURCE=$LAB/partinet_test_data/$SET/micrographs
PROJ=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/picks/partinet_v2/$SET
DENOISED="$PROJ/denoised"
DURABLE=$LAB/partinet_star_files_v2/conf_0.1
mkdir -p "$PROJ" "$DURABLE"

module purge
module load python/
cd "$REPO"
source "$REPO/partinet-env/bin/activate"
which partinet
partinet --version
git -C "$REPO" log -1 --format="PartiNet commit %h %ad %s" --date=short
nvidia-smi -L

partinet denoise \
  --source "$SOURCE" \
  --project "$PROJ" \
  --num_workers 16 \
  --img_format png \
  --device cpu

partinet detect \
  --weight "$WEIGHT" \
  --source "$DENOISED" \
  --project "$PROJ" \
  --name "$SET" \
  --img-size 1280 \
  --device 0,1,2,3 \
  --dy-thres 0.5

partinet star \
  --labels "$PROJ/$SET/labels" \
  --images "$DENOISED" \
  --output "$PROJ/$SET.star" \
  --conf 0.1

cp "$PROJ/$SET.star" "$DURABLE/$SET.star"
echo "picks: $(grep -c '\.mrc' "$PROJ/$SET.star") -> $DURABLE/$SET.star"
