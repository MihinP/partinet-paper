#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
# CryoTransformer pick on 1 GPU. Denoising is inside predict.py (not a separate stage).
# predict.py hardcodes test_data/${empiar}/images relative to its working directory.
# Needs float32 MRCs; 16-bit input breaks its OpenCV denoise.
set -euo pipefail
# shellcheck source=/dev/null
source "${CONFIG_FILE:-${ABLATION_ROOT:?}/config.env}"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-cryotransformer}"
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED=0
EMPIAR="${CRYOTRANSFORMER_EMPIAR}"
MIC_SRC="${SOURCE_USED:-$SOURCE_FLOAT32}"

init_run

# Runtime: the venv (CRYOTRANSFORMER_VENV + CRYOTRANSFORMER_REPO) when present, else the apptainer image.
if [[ -n "${CRYOTRANSFORMER_VENV:-}" && -x "$CRYOTRANSFORMER_VENV/bin/python" ]]; then
  RUNTIME=venv
elif [[ -f "${CRYOTRANSFORMER_SIF:-}" ]]; then
  RUNTIME=apptainer
else
  echo "Missing both venv ($CRYOTRANSFORMER_VENV) and container ($CRYOTRANSFORMER_SIF)" >&2
  exit 1
fi
echo "runtime=$RUNTIME" | tee -a "$OUTDIR/run.log"
if [[ ! -f "$CRYOTRANSFORMER_MODELS/CryoTransformer_pretrained_model.pth" ]]; then
  echo "Missing weights: $CRYOTRANSFORMER_MODELS/CryoTransformer_pretrained_model.pth" >&2
  exit 1
fi

test_root="${STAGE_ROOT:-$ABLATION_ROOT/inputs}/cryotransformer"
img_dir="$test_root/${EMPIAR}/images"
mkdir -p "$img_dir"
find "$img_dir" -maxdepth 1 \( -type l -o -type f \) -iname '*.mrc' -delete 2>/dev/null || true
echo "Hardlinking float32 doseweighted micrographs from $MIC_SRC into $img_dir" | tee -a "$OUTDIR/run.log"
n_src=0
while IFS= read -r -d '' f; do
  real=$(readlink -f "$f")
  ln -fn "$real" "$img_dir/$(basename "$f")"
  n_src=$((n_src + 1))
done < <(find "$MIC_SRC" -maxdepth 1 -type f -name "${MIC_GLOB:-*patch_aligned_doseweighted.mrc}" -print0)
n_linked=$(find "$img_dir" -maxdepth 1 -type f -iname '*.mrc' | wc -l)
n_symlinks=$(find "$img_dir" -maxdepth 1 -type l -iname '*.mrc' | wc -l)
echo "n_src=$n_src n_linked=$n_linked n_symlinks=$n_symlinks" | tee -a "$OUTDIR/run.log"
if [[ "$n_linked" -ne "$N_MICS" ]] || [[ "$n_symlinks" -ne 0 ]]; then
  echo "Expected $N_MICS real MRC files and 0 symlinks in $img_dir" >&2
  exit 1
fi

module purge
if [[ "$RUNTIME" == venv ]]; then
  # predict.py reads test_data/<empiar>/images and writes output/predictions relative to the working
  # directory; the code itself is imported from the repo (the script's directory).
  work="$OUTDIR/work"
  mkdir -p "$work" "$OUTDIR/predictions"
  ln -sfn "$test_root" "$work/test_data"
  ln -sfn "$OUTDIR" "$work/output"
  cd "$work"
  time_run detect \
    "$CRYOTRANSFORMER_VENV/bin/python" "$CRYOTRANSFORMER_REPO/predict.py" \
      --empiar "$EMPIAR" \
      --resume "$CRYOTRANSFORMER_MODELS/CryoTransformer_pretrained_model.pth" \
      --save_micrographs_with_encircled_proteins N \
      --remarks "${RUN_LABEL:-compute_ablation}"
  exit 0
fi
module load apptainer/1.4.1
export APPTAINER_CACHEDIR="${APPTAINER_CACHEDIR:-/vast/scratch/users/perera.m/.apptainer/cache}"
mkdir -p "$APPTAINER_CACHEDIR" "$OUTDIR/predictions"

time_run detect \
  apptainer exec --nv \
    --pwd /opt/CryoTransformer \
    -B "$CRYOTRANSFORMER_MODELS:/opt/CryoTransformer/pretrained_model" \
    -B "$test_root:/opt/CryoTransformer/test_data" \
    -B "$OUTDIR:/opt/CryoTransformer/output" \
    "$CRYOTRANSFORMER_SIF" python predict.py \
      --empiar "$EMPIAR" \
      --save_micrographs_with_encircled_proteins N \
      --remarks "${RUN_LABEL:-compute_ablation}"
