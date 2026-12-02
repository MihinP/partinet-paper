#!/bin/bash
#SBATCH --job-name=copy_mics
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8GB
#SBATCH --time=12:00:00
# Hard-copy (not link) the motion-corrected cryoppp micrographs into
# $ABLATION_ROOT/test_data/<ds>/images for CryoSegNet / CryoTransformer.
set -euo pipefail

ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
SRC_ROOT=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/partinet_test_data
DST_ROOT="$ROOT/test_data"
MANIFEST="$DST_ROOT/COPY_MANIFEST.tsv"

# dataset:n_mics
DATASETS=(10017:84 10081:300 10093:300 10345:300 10389A:164 10389B:136 10532:300 11056:305)

echo "copy start $(date -Is) on $(hostname)"
printf "dataset\tn_files\ttotal_bytes\tmd5_spotcheck\n" > "$MANIFEST.tmp"
fail=0
for entry in "${DATASETS[@]}"; do
  ds="${entry%%:*}"; want="${entry##*:}"
  src="$SRC_ROOT/$ds/micrographs"
  dst="$DST_ROOT/$ds/images"
  mkdir -p "$dst"
  echo "== $ds: $src -> $dst"
  # --copy-links dereferences any symlink so the destination holds real files.
  rsync -a --copy-links --include='*.mrc' --exclude='*' "$src/" "$dst/"

  n=$(find "$dst" -maxdepth 1 -type f -name '*.mrc' | wc -l)
  nlinks=$(find "$dst" -type l | wc -l)
  bytes=$(find "$dst" -maxdepth 1 -type f -name '*.mrc' -printf '%s\n' | awk '{s+=$1} END{print s+0}')
  # Per-file size comparison against the (dereferenced) source.
  size_mismatch=$(comm -3 \
    <(find -L "$src" -maxdepth 1 -type f -name '*.mrc' -printf '%f %s\n' | sort) \
    <(find "$dst" -maxdepth 1 -type f -name '*.mrc' -printf '%f %s\n' | sort) | wc -l)
  md5ok=yes
  while read -r f; do
    a=$(md5sum < "$src/$f" | cut -d' ' -f1); b=$(md5sum < "$dst/$f" | cut -d' ' -f1)
    [[ "$a" == "$b" ]] || { md5ok=no; echo "MD5 MISMATCH $ds/$f"; }
  done < <(ls "$dst" | shuf -n 5 --random-source=<(yes))
  echo "$ds n=$n (want $want) links=$nlinks size_mismatch=$size_mismatch md5=$md5ok bytes=$bytes"
  if [[ "$n" -ne "$want" || "$nlinks" -ne 0 || "$size_mismatch" -ne 0 || "$md5ok" != yes ]]; then
    echo "FAILED check for $ds" >&2; fail=1
  fi
  printf "%s\t%s\t%s\t%s\n" "$ds" "$n" "$bytes" "$md5ok" >> "$MANIFEST.tmp"
done
mv "$MANIFEST.tmp" "$MANIFEST"
cat "$MANIFEST"
echo "copy end $(date -Is) fail=$fail"
exit "$fail"
