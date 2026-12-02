#!/bin/bash
# Submit experiment 3: train JANNI/Topaz denoisers, then denoise + 1-GPU pick.
# PartiNet is skipped (no trainable AI denoiser).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
EXP=exp3_trained_denoise
BASE="$ABLATION_ROOT/$EXP"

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

echo "=== exp3 train denoisers + 1 GPU pick ==="
echo "PartiNet skipped (no AI denoiser to train)."

python3 "$ABLATION_ROOT/scripts/sample_train_movies.py" \
  --movie-dir "$MOVIE_DIR" \
  --n "$N_TRAIN_MOVIES" \
  --seed "$TRAIN_SEED" \
  --out "$BASE/train_movies.txt"

movie_subset="$BASE/cryolo/movies"
mkdir -p "$movie_subset" "$BASE/cryolo/even" "$BASE/cryolo/odd"
# Super-res movies; motion-corrected averages are 2x binned.
echo "$BIN_FROM_SUPERRES" > "$movie_subset/bin.txt"
while IFS= read -r movie; do
  ln -sfn "$movie" "$movie_subset/$(basename "$movie")"
done < "$BASE/train_movies.txt"
echo "symlinked $N_TRAIN_MOVIES movies into $movie_subset"

cy_train_out="$BASE/cryolo/janni_train"
cy_denoise_out="$BASE/cryolo/janni_denoise"
cy_detect_out="$BASE/cryolo/detect"
jid_cy_train=$(submit e3_janni_tr "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 48:00:00 \
  "$cy_train_out" "$ABLATION_ROOT/scripts/janni_train.sbatch" "" \
  METHOD=cryolo,STAGE=train,NGPU=1,MOVIE_SUBSET="$movie_subset",EVEN_DIR="$BASE/cryolo/even",ODD_DIR="$BASE/cryolo/odd",DEVICE_USED=0)
jid_cy_denoise=$(submit e3_janni_dn "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_denoise_out" "$ABLATION_ROOT/scripts/janni_denoise.sbatch" "$jid_cy_train" \
  METHOD=cryolo,STAGE=denoise,NGPU=1,SOURCE_USED="$SOURCE",MODEL_USED="$cy_train_out/janni_trained.h5",DEVICE_USED=0)
jid_cy_det=$(submit e3_cy_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$cy_detect_out" "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "$jid_cy_denoise" \
  METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$cy_denoise_out/denoised",CONF_USED="$CRYOLO_CONF_JANNI",WEIGHT_USED="$CRYOLO_MODEL_JANNI",CRYOLO_OTF=0)
echo "JANNI train=$jid_cy_train denoise=$jid_cy_denoise detect=$jid_cy_det"

mkdir -p "$BASE/topaz/even_odd_logs" "$BASE/topaz/even" "$BASE/topaz/odd"
jid_even=$(submit e3_tz_even "$CPU_PARTITION" "" 16 64GB 48:00:00 \
  "$BASE/topaz/even_odd_logs" "$ABLATION_ROOT/scripts/make_even_odd.sbatch" "" \
  METHOD=topaz,STAGE=even_odd,NGPU=0,LIST="$BASE/train_movies.txt",EVEN_DIR="$BASE/topaz/even",ODD_DIR="$BASE/topaz/odd")

tz_train_out="$BASE/topaz/train"
tz_denoise_out="$BASE/topaz/denoise"
tz_detect_out="$BASE/topaz/detect"
jid_tz_train=$(submit e3_tz_tr "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 48:00:00 \
  "$tz_train_out" "$ABLATION_ROOT/scripts/topaz_train.sbatch" "$jid_even" \
  METHOD=topaz,STAGE=train,NGPU=1,EVEN_DIR="$BASE/topaz/even",ODD_DIR="$BASE/topaz/odd",DEVICE_USED=0)

# Denoise must read the trained checkpoint path written by the train job.
# Wrapper sbatch is generated so MODEL_USED is resolved on the compute node.
wrap="$tz_denoise_out/run_denoise.sbatch"
mkdir -p "$tz_denoise_out"
cat > "$wrap" <<EOF
#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
set -euo pipefail
source "$ABLATION_ROOT/config.env"
MODEL=\$(cat "$tz_train_out/model_path.txt")
export ABLATION_ROOT OUTDIR="$tz_denoise_out" EXPERIMENT="$EXP"
export METHOD=topaz STAGE=denoise NGPU=1 NCPU=$GPU_CPUS_DEFAULT
export SOURCE_USED="$SOURCE" MODEL_USED="\$MODEL" DEVICE_USED=0
exec bash "$ABLATION_ROOT/scripts/topaz_denoise.sbatch"
EOF

chmod +x "$wrap"
jid_tz_denoise=$(sbatch --parsable \
  --job-name=e3_tz_dn \
  --partition="$GPU_PARTITION" \
  --gres="${GPU_GRES}:1" \
  --cpus-per-task="$GPU_CPUS_DEFAULT" \
  --mem=490GB \
  --time=24:00:00 \
  --nodes=1 --ntasks=1 \
  --dependency="afterok:${jid_tz_train}" \
  -o "$tz_denoise_out/%x_%j.out" \
  -e "$tz_denoise_out/%x_%j.err" \
  --export=ALL,ABLATION_ROOT="$ABLATION_ROOT" \
  "$wrap")
jid_tz_denoise=${jid_tz_denoise%%;*}

jid_tz_det=$(submit e3_tz_det "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$tz_detect_out" "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "$jid_tz_denoise" \
  METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$tz_denoise_out/denoised")
echo "Topaz even_odd=$jid_even train=$jid_tz_train denoise=$jid_tz_denoise detect=$jid_tz_det"

echo "exp3 submitted"
