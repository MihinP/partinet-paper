#!/bin/bash
# exp6: PartiNet confidence sweep on PartiNet-denoised EMPIAR-10676 micrographs.
# Needs `exp6_cs.py upstream` to have completed (W3 patch motion in P23). Builds the
# doseweighted symlink dir from the manifest, then chains:
#   partinet denoise (16 CPU) -> partinet detect --conf-thres 0 (1 A30) -> STAR sweep + P/R/F1.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT

EXP="$ABLATION_ROOT/exp6_conf_sweep"
MANIFEST="$EXP/cs_manifest.json"
MICS="$EXP/inputs/micrographs"

mc_dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['motioncorrected_dir'])" "$MANIFEST")
mkdir -p "$MICS"
find "$mc_dir" -maxdepth 1 -name '*_patch_aligned_doseweighted.mrc' -exec ln -sf -t "$MICS" {} +
n=$(find "$MICS" -maxdepth 1 -name '*_patch_aligned_doseweighted.mrc' -xtype f | wc -l)
if [[ "$n" -ne "$N_MICS" ]]; then
  echo "expected $N_MICS doseweighted MRCs in $MICS (from $mc_dir), found $n" >&2
  exit 1
fi

# Motion correction must be 16-bit (MRC mode 12, float16), matching exp2's 16bit_motioncorrect input.
bad=$(python3 - "$MICS" <<'PY'
import struct, sys
from pathlib import Path
files = sorted(Path(sys.argv[1]).glob("*_patch_aligned_doseweighted.mrc"))
for p in files[:: max(1, len(files) // 20)]:
    with p.open("rb") as f:
        nx, ny, nz, mode = struct.unpack("<4i", f.read(16))
    if mode != 12:
        print(f"{p.name} mode={mode} size={nx}x{ny}")
PY
)
if [[ -n "$bad" ]]; then
  echo "expected 16-bit (MRC mode 12) micrographs, got:" >&2
  echo "$bad" >&2
  exit 1
fi

submit() {
  local name="$1" part="$2" gres="$3" ncpu="$4" mem="$5" time="$6" out="$7" script="$8" dep="$9"
  shift 9
  mkdir -p "$out"
  local extra=()
  [[ -n "$gres" ]] && extra+=(--gres="$gres")
  [[ -n "$dep" ]] && extra+=(--dependency="afterok:${dep}")
  local jid
  jid=$(sbatch --parsable \
    --job-name="$name" --partition="$part" --cpus-per-task="$ncpu" --mem="$mem" --time="$time" \
    --nodes=1 --ntasks=1 -o "$out/%x_%j.out" -e "$out/%x_%j.err" \
    "${extra[@]}" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$ncpu","$@" \
    "$script")
  echo "${jid%%;*}"
}

jid_den=$(submit e6_pn_denoise "$CPU_PARTITION" "" 16 100GB 48:00:00 \
  "$EXP/denoise" "$ABLATION_ROOT/scripts/partinet_denoise.sbatch" "" \
  EXPERIMENT=exp6_conf_sweep,METHOD=partinet,STAGE=denoise,SOURCE_USED="$MICS")
jid_det=$(submit e6_pn_detect "$GPU_PARTITION" "${GPU_GRES}:1" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 \
  "$EXP/detect" "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "$jid_den" \
  EXPERIMENT=exp6_conf_sweep,METHOD=partinet,STAGE=detect,NGPU=1,CONF_THRES=0,SOURCE_USED="$EXP/denoise/denoised",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED")
jid_star=$(submit e6_star_sweep "$CPU_PARTITION" "" 8 32GB 08:00:00 \
  "$EXP" "$ABLATION_ROOT/scripts/exp6_star_sweep.sbatch" "$jid_det" \
  EXPERIMENT=exp6_conf_sweep)
echo "e6_pn_denoise=$jid_den e6_pn_detect=$jid_det e6_star_sweep=$jid_star"
