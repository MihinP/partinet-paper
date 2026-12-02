#!/bin/bash
# Rerun crYOLO + JANNI for experiments 2 and 3 after the float16 overflow fix
# (janni_denoise.sbatch casts to float32) and the stale-cbox fix (cryolo_predict.sbatch).
# Exp3 rebuilds the training even/odd half-sums; logs go under cryolo/ so the
# Topaz even_odd timings in topaz/even_odd_logs are kept. Exp3 training is skipped
# when janni_trained.h5 already exists.
# MIC_SOURCE overrides the 16-bit doseweighted micrograph dir (default $SOURCE).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
MIC_SOURCE="${MIC_SOURCE:-$SOURCE}"
echo "micrographs: $MIC_SOURCE"

submit() {
  local name="$1" part="$2" gres="$3" ncpu="$4" mem="$5" time="$6" out="$7" script="$8" dep="$9"
  shift 9
  mkdir -p "$out"
  extra=()
  if [[ -n "$gres" ]]; then
    extra+=(--gres="$gres")
  fi
  if [[ -n "$dep" ]]; then
    extra+=(--dependency="afterok:${dep}")
  fi
  local jid
  jid=$(sbatch --parsable \
    --job-name="$name" \
    --partition="$part" \
    --cpus-per-task="$ncpu" \
    --mem="$mem" \
    --time="$time" \
    --nodes=1 \
    --ntasks=1 \
    -o "$out/%x_%j.out" \
    -e "$out/%x_%j.err" \
    "${extra[@]}" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$ncpu",EXPERIMENT="$EXP","$@" \
    "$script")
  echo "${jid%%;*}"
}

echo "=== exp2 crYOLO: pretrained JANNI denoise + pick ==="
EXP=exp2_pretrained_denoise
BASE="$ABLATION_ROOT/$EXP"
cy_denoise_out="$BASE/cryolo/janni"
cy_detect_out="$BASE/cryolo/detect"
jid_e2_denoise=$(submit e2_janni "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_denoise_out" "$ABLATION_ROOT/scripts/janni_denoise.sbatch" "" \
  METHOD=cryolo,STAGE=denoise,NGPU=1,SOURCE_USED="$MIC_SOURCE",MODEL_USED="$JANNI_MODEL",DEVICE_USED=0)
jid_e2_det=$(submit e2_cy_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_detect_out" "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "$jid_e2_denoise" \
  METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$cy_denoise_out/denoised",CONF_USED="$CRYOLO_CONF_JANNI",WEIGHT_USED="$CRYOLO_MODEL_JANNI",CRYOLO_OTF=0)
echo "exp2 JANNI denoise=$jid_e2_denoise detect=$jid_e2_det"

echo "=== exp3 crYOLO: train JANNI + denoise + pick ==="
EXP=exp3_trained_denoise
BASE="$ABLATION_ROOT/$EXP"

cy_train_out="$BASE/cryolo/janni_train"
cy_denoise_out="$BASE/cryolo/janni_denoise"
cy_detect_out="$BASE/cryolo/detect"
jid_cy_train=""
if [[ -s "$cy_train_out/janni_trained.h5" ]]; then
  echo "using existing $cy_train_out/janni_trained.h5"
else
python3 "$ABLATION_ROOT/scripts/sample_train_movies.py" \
  --movie-dir "$MOVIE_DIR" \
  --n "$N_TRAIN_MOVIES" \
  --seed "$TRAIN_SEED" \
  --out "$BASE/train_movies.txt"

movie_subset="$BASE/cryolo/movies"
rm -rf "$movie_subset"
mkdir -p "$movie_subset"
# Super-res movies; motion-corrected averages are 2x binned.
echo "$BIN_FROM_SUPERRES" > "$movie_subset/bin.txt"
while IFS= read -r movie; do
  ln -sfn "$movie" "$movie_subset/$(basename "$movie")"
done < "$BASE/train_movies.txt"
echo "symlinked $N_TRAIN_MOVIES movies into $movie_subset"

# janni_train.sbatch seeds JANNI even/odd from topaz/even and topaz/odd.
jid_even=$(submit e3_cy_even "$CPU_PARTITION" "" 16 64GB 48:00:00 \
  "$BASE/cryolo/even_odd_logs" "$ABLATION_ROOT/scripts/make_even_odd.sbatch" "" \
  METHOD=cryolo,STAGE=even_odd,NGPU=0,LIST="$BASE/train_movies.txt",EVEN_DIR="$BASE/topaz/even",ODD_DIR="$BASE/topaz/odd")

rm -rf "$BASE/cryolo/even" "$BASE/cryolo/odd"
jid_cy_train=$(submit e3_janni_tr "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 48:00:00 \
  "$cy_train_out" "$ABLATION_ROOT/scripts/janni_train.sbatch" "$jid_even" \
  METHOD=cryolo,STAGE=train,NGPU=1,MOVIE_SUBSET="$movie_subset",EVEN_DIR="$BASE/cryolo/even",ODD_DIR="$BASE/cryolo/odd",DEVICE_USED=0)
echo "exp3 even_odd=$jid_even JANNI train=$jid_cy_train"
fi
jid_cy_denoise=$(submit e3_janni_dn "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_denoise_out" "$ABLATION_ROOT/scripts/janni_denoise.sbatch" "$jid_cy_train" \
  METHOD=cryolo,STAGE=denoise,NGPU=1,SOURCE_USED="$MIC_SOURCE",MODEL_USED="$cy_train_out/janni_trained.h5",DEVICE_USED=0)
jid_cy_det=$(submit e3_cy_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_detect_out" "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "$jid_cy_denoise" \
  METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$cy_denoise_out/denoised",CONF_USED="$CRYOLO_CONF_JANNI",WEIGHT_USED="$CRYOLO_MODEL_JANNI",CRYOLO_OTF=0)
echo "exp3 JANNI denoise=$jid_cy_denoise detect=$jid_cy_det"
