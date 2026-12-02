#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
# CryoSegNet pick on 1 GPU. utils.denoise.denoise runs inside generate_starfile (no separate denoise stage).
# Needs float32 MRCs; 16-bit input breaks its OpenCV denoise.
set -euo pipefail
# shellcheck source=/dev/null
source "${CONFIG_FILE:-${ABLATION_ROOT:?}/config.env}"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-cryosegnet}"
MIC_SRC="${SOURCE_USED:-$SOURCE_FLOAT32}"
STAGE_DIR="${STAGE_ROOT:-$ABLATION_ROOT/inputs}/cryosegnet/micrographs"
export SOURCE_USED="$MIC_SRC"
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED=0

init_run

# Runtime: the venv (CRYOSEGNET_VENV + CRYOSEGNET_REPO) when present, else the apptainer image.
if [[ -n "${CRYOSEGNET_VENV:-}" && -x "$CRYOSEGNET_VENV/bin/python" ]]; then
  RUNTIME=venv
elif [[ -f "${CRYOSEGNET_SIF:-}" ]]; then
  RUNTIME=apptainer
else
  echo "Missing both venv ($CRYOSEGNET_VENV) and container ($CRYOSEGNET_SIF)" >&2
  exit 1
fi
echo "runtime=$RUNTIME" | tee -a "$OUTDIR/run.log"
for f in cryosegnet.pth sam_vit_h_4b8939.pth; do
  if [[ ! -f "$CRYOSEGNET_MODELS/$f" ]]; then
    echo "Missing weights: $CRYOSEGNET_MODELS/$f" >&2
    exit 1
  fi
done

mkdir -p "$STAGE_DIR"
find "$STAGE_DIR" -maxdepth 1 \( -type l -o -type f \) -iname '*.mrc' -delete 2>/dev/null || true
echo "Hardlinking float32 doseweighted micrographs from $MIC_SRC into $STAGE_DIR" | tee -a "$OUTDIR/run.log"
while IFS= read -r -d '' f; do
  real=$(readlink -f "$f")
  ln -fn "$real" "$STAGE_DIR/$(basename "$f")"
done < <(find "$MIC_SRC" -maxdepth 1 -type f -name "${MIC_GLOB:-*patch_aligned_doseweighted.mrc}" -print0)
n_src=$(find "$STAGE_DIR" -maxdepth 1 -type f -iname '*.mrc' | wc -l)
n_symlinks=$(find "$STAGE_DIR" -maxdepth 1 -type l -iname '*.mrc' | wc -l)
echo "n_micrographs=$n_src n_symlinks=$n_symlinks STAGE_DIR=$STAGE_DIR" | tee -a "$OUTDIR/run.log"
if [[ "$n_src" -ne "$N_MICS" ]] || [[ "$n_symlinks" -ne 0 ]]; then
  echo "Expected $N_MICS real MRC files and 0 symlinks in $STAGE_DIR" >&2
  exit 1
fi

module purge
if [[ "$RUNTIME" == venv ]]; then
  mkdir -p "$OUTDIR/star_files" "$OUTDIR/results"
  cd "$CRYOSEGNET_REPO"
  time_run detect \
    "$CRYOSEGNET_VENV/bin/python" generate_starfile_new_data_mrc.py \
      --my_dataset_path "$STAGE_DIR" \
      --output_path "$OUTDIR" \
      --cryosegnet_checkpoint "$CRYOSEGNET_MODELS/cryosegnet.pth" \
      --sam_checkpoint "$CRYOSEGNET_MODELS/sam_vit_h_4b8939.pth" \
      --file_name "${RUN_LABEL:-compute_ablation}.star"
  exit 0
fi
module load apptainer/1.4.1
export APPTAINER_CACHEDIR="${APPTAINER_CACHEDIR:-/vast/scratch/users/perera.m/.apptainer/cache}"
mkdir -p "$APPTAINER_CACHEDIR" "$OUTDIR/star_files" "$OUTDIR/results"

time_run detect \
  apptainer exec --nv \
    --pwd /opt/CryoSegNet \
    -B "$CRYOSEGNET_MODELS:/opt/CryoSegNet/pretrained_models" \
    -B "$STAGE_DIR:/opt/CryoSegNet/my_dataset" \
    -B "$OUTDIR:/opt/CryoSegNet/output" \
    "$CRYOSEGNET_SIF" python generate_starfile_new_data_mrc.py \
      --file_name "${RUN_LABEL:-compute_ablation}.star"
