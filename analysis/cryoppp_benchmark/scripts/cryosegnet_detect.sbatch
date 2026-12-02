#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
# CryoSegNet pick on 1 GPU for one cryoppp dataset, from the venv.
# Requires: ABLATION_ROOT, OUTDIR, DATASET, N_MICS (rest from config.env).
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-cryosegnet}"
DATASET="${DATASET:?DATASET required}"
MIC_DIR="${MIC_DIR:-$MIC_ROOT/$DATASET/images}"
export N_MICS="${N_MICS:?N_MICS required}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED=0

init_run

if [[ ! -x "$CRYOSEGNET_VENV/bin/python" ]]; then
  echo "Missing venv: $CRYOSEGNET_VENV" >&2
  exit 1
fi
for f in cryosegnet.pth sam_vit_h_4b8939.pth; do
  if [[ ! -f "$CRYOSEGNET_MODELS/$f" ]]; then
    echo "Missing weights: $CRYOSEGNET_MODELS/$f" >&2
    exit 1
  fi
done
if [[ ! -d "$MIC_DIR" ]]; then
  echo "Missing micrograph dir: $MIC_DIR" >&2
  exit 1
fi

n_src=$(find "$MIC_DIR" -maxdepth 1 -type f -iname '*.mrc' | wc -l)
echo "n_micrographs=$n_src MIC_DIR=$MIC_DIR" | tee -a "$OUTDIR/run.log"
if [[ "$n_src" -ne "$N_MICS" ]]; then
  echo "Expected $N_MICS MRC files in $MIC_DIR, found $n_src" >&2
  exit 1
fi

module purge
module load CUDA/11.8
mkdir -p "$OUTDIR/star_files" "$OUTDIR/results"
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1

STAR_NAME="${DATASET}.star"
# The repo's modules (config, dataset, models, utils) load from the script dir;
# every path is passed explicitly, so the working dir only needs to be writable.
cd "$OUTDIR"
time_run detect \
  "$CRYOSEGNET_VENV/bin/python" "$CRYOSEGNET_REPO/generate_starfile_new_data_mrc.py" \
    --my_dataset_path "$MIC_DIR" \
    --output_path "$OUTDIR" \
    --cryosegnet_checkpoint "$CRYOSEGNET_MODELS/cryosegnet.pth" \
    --sam_checkpoint "$CRYOSEGNET_MODELS/sam_vit_h_4b8939.pth" \
    --device cuda:0 \
    --file_name "$STAR_NAME"

if [[ ! -s "$OUTDIR/star_files/$STAR_NAME" ]]; then
  echo "Expected star missing or empty: $OUTDIR/star_files/$STAR_NAME" >&2
  exit 1
fi
n_picks=$(grep -c '\.mrc' "$OUTDIR/star_files/$STAR_NAME" || true)
echo "Wrote $OUTDIR/star_files/$STAR_NAME n_picks=$n_picks" | tee -a "$OUTDIR/run.log"
