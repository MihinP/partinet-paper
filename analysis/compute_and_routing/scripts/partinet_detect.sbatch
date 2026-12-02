#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=24:00:00
#SBATCH --mem=100GB
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-detect}"
export METHOD="${METHOD:-partinet}"
SOURCE_USED="${SOURCE_USED:-$SOURCE}"
WEIGHT_USED="${WEIGHT_USED:-$PARTINET_WEIGHT_RAW}"
export SOURCE_USED WEIGHT_USED
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-0}"
export NCPU="${NCPU:-$PARTINET_GPU_CPUS}"

init_run

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cd "$PARTINET_REPO"
which partinet
python -c "import partinet; print('partinet ok')"

if [[ "${NGPU:-0}" -gt 0 ]]; then
  DEVICE_USED=$(gpu_id_csv "$NGPU")
else
  DEVICE_USED=cpu
fi
export DEVICE_USED

time_run detect \
  partinet detect \
    --weight "$WEIGHT_USED" \
    --source "$SOURCE_USED" \
    --project "$OUTDIR" \
    --name run \
    --img-size "$PARTINET_IMG_SIZE" \
    --device "$DEVICE_USED" \
    --dy-thres "${DY_THRES:-$PARTINET_DY_THRES}" \
    --conf-thres "${CONF_THRES:-0.1}" \
    --exist-ok
