#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
# CryoTransformer pick on 1 GPU for one cryoppp dataset, from the venv.
# predict.py reads test_data/<ds>/images and writes output/predictions/... relative
# to the working dir, so it runs from $ABLATION_ROOT (MIC_ROOT=$ABLATION_ROOT/test_data).
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-cryotransformer}"
DATASET="${DATASET:?DATASET required}"
export N_MICS="${N_MICS:?N_MICS required}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED=0
MIC_DIR="$ABLATION_ROOT/test_data/$DATASET/images"

init_run

if [[ ! -x "$CRYOTRANSFORMER_VENV/bin/python" ]]; then
  echo "Missing venv: $CRYOTRANSFORMER_VENV" >&2
  exit 1
fi
WEIGHTS="$CRYOTRANSFORMER_MODELS/CryoTransformer_pretrained_model.pth"
if [[ ! -f "$WEIGHTS" ]]; then
  echo "Missing weights: $WEIGHTS" >&2
  exit 1
fi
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
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TORCH_HOME

cd "$ABLATION_ROOT"
pred_glob="$ABLATION_ROOT/output/predictions/predictions_EMPIAR_${DATASET}_remarks_cryoppp_ablation_timestamp_*"
time_run detect \
  "$CRYOTRANSFORMER_VENV/bin/python" "$CRYOTRANSFORMER_REPO/predict.py" \
    --empiar "$DATASET" \
    --save_micrographs_with_encircled_proteins N \
    --remarks cryoppp_ablation \
    --resume "$WEIGHTS"

# Real file (not symlink): CryoSPARC import path validation rejects symlinks.
stable_star="$OUTDIR/${DATASET}.star"
# shellcheck disable=SC2086
found=$(find $pred_glob -type f -name '*_star_file.star' 2>/dev/null | sort | tail -n 1 || true)
if [[ -z "$found" ]]; then
  echo "No CryoTransformer star_file.star under $pred_glob" >&2
  exit 1
fi
cp -f "$found" "$stable_star"
n_picks=$(grep -c '\.mrc' "$stable_star" || true)
echo "Stable star copied $found -> $stable_star n_picks=$n_picks" | tee -a "$OUTDIR/run.log"
