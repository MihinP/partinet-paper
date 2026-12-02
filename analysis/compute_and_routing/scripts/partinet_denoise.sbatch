#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-denoise}"
export METHOD="${METHOD:-partinet}"
SOURCE_USED="${SOURCE_USED:-$SOURCE}"
export SOURCE_USED
export N_MICS="${N_MICS}"
export NGPU="${NGPU:-0}"
export NCPU="${NCPU:-16}"
export DEVICE_USED=cpu

init_run

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cd "$PARTINET_REPO"
which partinet

time_run denoise \
  partinet denoise \
    --source "$SOURCE_USED" \
    --project "$OUTDIR" \
    --num_workers "$NCPU" \
    --img_format png \
    --device cpu
