#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32GB
#SBATCH --time=24:00:00
#SBATCH --partition=regular
# Convert 16-bit motion-corrected MRCs to PNG with EMAN2 for PartiNet.
set -euo pipefail

SRC="${SRC:?}"
DST="${DST:?}"
N_EXPECTED="${N_EXPECTED:-2484}"

mkdir -p "$DST"
echo "===== convert start $(date -Is) src=$SRC dst=$DST ====="

module purge
module load EMAN2
which e2proc2d.py

n_mrc=$(find -L "$SRC" -maxdepth 1 -type f -name '*.mrc' | wc -l)
echo "n_mrc=$n_mrc"
if [[ "$n_mrc" -ne "$N_EXPECTED" ]]; then
  echo "Expected $N_EXPECTED MRC files in $SRC, found $n_mrc" >&2
  exit 1
fi

set +e
# shellcheck disable=SC2086
e2proc2d.py "$SRC"/*.mrc "$DST/@.png"
rc=$?
set -e
if [[ "$rc" -ne 0 ]]; then
  echo "Wildcard e2proc2d failed (rc=$rc); converting one file at a time" >&2
  while IFS= read -r -d '' f; do
    base=$(basename "$f" .mrc)
    e2proc2d.py "$f" "$DST/${base}.png"
  done < <(find -L "$SRC" -maxdepth 1 -type f -name '*.mrc' -print0)
fi

n_png=$(find "$DST" -maxdepth 1 -type f -name '*.png' | wc -l)
echo "n_png=$n_png"
if [[ "$n_png" -ne "$N_EXPECTED" ]]; then
  echo "Expected $N_EXPECTED PNG files in $DST, found $n_png" >&2
  exit 1
fi
echo "===== convert end $(date -Is) ====="
