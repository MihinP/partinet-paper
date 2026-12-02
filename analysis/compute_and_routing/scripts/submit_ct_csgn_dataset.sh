#!/bin/bash
# 1-GPU CryoTransformer and CryoSegNet picks for any dataset described by a config env file.
# Usage: bash scripts/submit_ct_csgn_dataset.sh <config.env>
# The config must define (on top of the config.env keys): DATASET, OUT_ROOT, STAGE_ROOT, RUN_LABEL,
# SOURCE_FLOAT32, N_MICS, CRYOTRANSFORMER_EMPIAR. MIC_GLOB is optional.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONFIG_FILE="$(readlink -f "${1:?usage: $0 <config.env>}")"
# shellcheck source=/dev/null
source "$CONFIG_FILE"
export ABLATION_ROOT CONFIG_FILE
: "${DATASET:?}" "${OUT_ROOT:?}" "${STAGE_ROOT:?}" "${RUN_LABEL:?}" "${SOURCE_FLOAT32:?}" "${N_MICS:?}"
MIC_GLOB="${MIC_GLOB:-*patch_aligned_doseweighted.mrc}"

echo "=== Checking inputs in $SOURCE_FLOAT32 (pattern $MIC_GLOB) ==="
python3 - "$SOURCE_FLOAT32" "$MIC_GLOB" "$N_MICS" <<'PY'
import struct, sys
from pathlib import Path
src, pattern, expected = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
files = sorted(p for p in src.glob(pattern) if p.is_file())
bad = []
for p in files:
    with open(p, "rb") as f:
        nx, ny, nz, mode = struct.unpack("<4i", f.read(16))
    if mode != 2:
        bad.append((p.name, mode))
print(f"n_files={len(files)} expected={expected} non_float32={len(bad)}")
if bad:
    print("first non-mode-2 files:", bad[:5])
if len(files) != expected or bad:
    sys.exit("input check failed: need N_MICS float32 (MRC mode 2) micrographs")
PY

submit() {
  local name="$1" out="$2" script="$3"
  shift 3
  mkdir -p "$out"
  local jid
  jid=$(sbatch --parsable \
    --job-name="$name" \
    --partition="$GPU_PARTITION" \
    --gres="${GPU_GRES}:1" \
    --cpus-per-task="$GPU_CPUS_DEFAULT" \
    --mem="$GPU_MEM" \
    --time=48:00:00 \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",CONFIG_FILE="$CONFIG_FILE",STAGE_ROOT="$STAGE_ROOT",RUN_LABEL="$RUN_LABEL",MIC_GLOB="$MIC_GLOB",OUTDIR="$out",NCPU="$GPU_CPUS_DEFAULT",NGPU=1,EXPERIMENT="$DATASET","$@" \
    "$script")
  echo "${jid%%;*}"
}

echo "=== CryoTransformer 1 GPU (integrated denoise) ==="
jid_ct=$(submit "${DATASET}_ct_g1" \
  "$OUT_ROOT/cryotransformer/gpu1" \
  "$ROOT/scripts/cryotransformer_detect.sbatch" \
  METHOD=cryotransformer,STAGE=detect,SOURCE_USED="$SOURCE_FLOAT32")
echo "${DATASET}_ct_g1=$jid_ct"

echo "=== CryoSegNet 1 GPU (integrated denoise) ==="
jid_cs=$(submit "${DATASET}_csgn_g1" \
  "$OUT_ROOT/cryosegnet/gpu1" \
  "$ROOT/scripts/cryosegnet_detect.sbatch" \
  METHOD=cryosegnet,STAGE=detect,SOURCE_USED="$SOURCE_FLOAT32")
echo "${DATASET}_csgn_g1=$jid_cs"

echo "submitted; outputs under $OUT_ROOT/{cryotransformer,cryosegnet}/gpu1"
