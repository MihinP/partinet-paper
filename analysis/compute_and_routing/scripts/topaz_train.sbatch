#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=48:00:00
#SBATCH --mem=100GB
# Topaz denoiser training on even/odd half-sums. Single GPU.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/scripts/common.sh"

export STAGE="${STAGE:-train}"
export METHOD="${METHOD:-topaz}"
export N_MICS="${N_TRAIN_MOVIES}"
export N_ITEMS="${N_TRAIN_MOVIES}"
export NGPU="${NGPU:-1}"
export NCPU="${NCPU:-$GPU_CPUS_DEFAULT}"
export DEVICE_USED="${DEVICE_USED:-0}"

EVEN_DIR="${EVEN_DIR:-$ABLATION_ROOT/exp3_trained_denoise/topaz/even}"
ODD_DIR="${ODD_DIR:-$ABLATION_ROOT/exp3_trained_denoise/topaz/odd}"
SAVE_PREFIX="${SAVE_PREFIX:-$OUTDIR/topaz_denoise}"
export WEIGHT_USED="$SAVE_PREFIX"

init_run

module purge
module load "$TOPAZ_MODULE"
mkdir -p "$OUTDIR"

time_run train \
  topaz denoise \
    -a "$EVEN_DIR" \
    -b "$ODD_DIR" \
    --save-prefix "$SAVE_PREFIX" \
    --save-interval 10 \
    -d "$DEVICE_USED" \
    -j "$NCPU"

python3 - "$OUTDIR" "$SAVE_PREFIX" <<'PY'
import sys
from pathlib import Path
outdir = Path(sys.argv[1])
prefix = Path(sys.argv[2])
cands = sorted(prefix.parent.glob(prefix.name + "*.sav"), key=lambda p: p.stat().st_mtime)
if not cands:
    cands = sorted(outdir.glob("*.sav"), key=lambda p: p.stat().st_mtime)
if not cands:
    raise SystemExit("no Topaz .sav checkpoint written")
best = [p for p in cands if "best" in p.name.lower()]
chosen = best[-1] if best else cands[-1]
(outdir / "model_path.txt").write_text(str(chosen) + "\n")
print("trained model:", chosen)
PY
