#!/bin/bash
# Submit experiment 7: picker x denoiser combinations missing from exp2/3/5, all on the
# re-motion-corrected J99 micrographs (exp6). The CryoSPARC-denoised arm is driven by
# exp7_cs_watcher.sbatch, because it waits on a CryoSPARC job.
#   Topaz  on JANNI pretrained/trained, PartiNet, Topaz pretrained/trained
#   crYOLO on Topaz pretrained/trained, PartiNet (JANNI nn-general model, no filter)
#   PartiNet on JANNI pretrained, Topaz pretrained
# Job ids are written to exp7_cross_denoise/jobs.env for the watcher.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
EXP=exp7_cross_denoise
BASE="$ABLATION_ROOT/$EXP"
JOBS="$BASE/jobs.env"

MICS="$ABLATION_ROOT/exp6_conf_sweep/inputs/micrographs"
JANNI_PRE="$ABLATION_ROOT/exp2_pretrained_denoise/cryolo/janni/denoised/input_float32"
JANNI_TR="$ABLATION_ROOT/exp3_trained_denoise/cryolo/janni_denoise/denoised/input_float32"
PN_PNG="$ABLATION_ROOT/exp6_conf_sweep/denoise/denoised"
PN_MRC="$BASE/inputs/partinet_mrc"
TOPAZ_EVEN="$ABLATION_ROOT/exp3_trained_denoise/topaz/even"
TOPAZ_ODD="$ABLATION_ROOT/exp3_trained_denoise/topaz/odd"

for d in "$MICS" "$JANNI_PRE" "$JANNI_TR" "$PN_PNG"; do
  n=$(find -L "$d" -maxdepth 1 -type f \( -name '*.mrc' -o -name '*.png' \) | wc -l)
  [[ "$n" -eq "$N_MICS" ]] || { echo "expected $N_MICS micrographs in $d, found $n" >&2; exit 1; }
done
for d in "$TOPAZ_EVEN" "$TOPAZ_ODD"; do
  n=$(find "$d" -maxdepth 1 -name '*.mrc' | wc -l)
  [[ "$n" -eq "$N_TRAIN_MOVIES" ]] || { echo "expected $N_TRAIN_MOVIES half-sums in $d, found $n" >&2; exit 1; }
done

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
  jid="${jid%%;*}"
  echo "$name=$jid" >> "$JOBS"
  echo "$jid"
}

topaz_pick() {  # name source dep
  submit "e7_tz_$1" "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
    "$BASE/picks/topaz_$1" "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "$3" \
    METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$2"
}

cryolo_pick() {  # name source dep
  submit "e7_cy_$1" "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
    "$BASE/picks/cryolo_$1" "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "$3" \
    METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$2",CONF_USED="$CRYOLO_CONF_JANNI",WEIGHT_USED="$CRYOLO_MODEL_JANNI",CRYOLO_OTF=0
}

partinet_pick() {  # name source dep star_dep; STAR export + scoring writes pick_scores.csv, so star jobs are serialised
  local out="$BASE/picks/partinet_$1" det
  det=$(submit "e7_pn_$1" "$GPU_PARTITION" "${GPU_GRES}:4" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 \
    "$out" "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "$3" \
    METHOD=partinet,STAGE=detect,NGPU=4,SOURCE_USED="$2",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED")
  submit "e7_pn_star_$1" "$CPU_PARTITION" "" 8 32GB 08:00:00 \
    "$out" "$ABLATION_ROOT/scripts/partinet_star_score.sbatch" "${det}${4:+:$4}" \
    LABELS="$out/run/labels",IMAGES="$2",STAR_OUT="$out/partinet_particles.star",RUN_NAME="partinet_$1_gpu4"
}

mkdir -p "$BASE"
: > "$JOBS"
echo "=== exp7 picker x denoiser ==="

# PartiNet PNGs -> int16 MRC (Topaz cannot read PNG).
mkdir -p "$BASE/inputs/logs"
jid_png=$(sbatch --parsable --job-name=e7_png2mrc --partition="$CPU_PARTITION" --cpus-per-task=16 --mem=64GB \
  --time=08:00:00 --nodes=1 --ntasks=1 -o "$BASE/inputs/logs/%x_%j.out" -e "$BASE/inputs/logs/%x_%j.err" \
  --wrap="module load python/ && source '$PARTINET_ENV' && python3 '$ABLATION_ROOT/scripts/png_to_mrc.py' --src '$PN_PNG' --dst '$PN_MRC' --workers 16")
jid_png="${jid_png%%;*}"
echo "e7_png2mrc=$jid_png" >> "$JOBS"

# Topaz denoise: pretrained unet, and a model retrained on the exp3 even/odd half-sums.
tz_pre="$BASE/denoise/topaz_pretrained"
jid_tz_pre=$(submit e7_tz_dn_pre "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" 490GB 24:00:00 \
  "$tz_pre" "$ABLATION_ROOT/scripts/topaz_denoise.sbatch" "" \
  METHOD=topaz,STAGE=denoise,NGPU=1,SOURCE_USED="$MICS",MODEL_USED="$TOPAZ_PRETRAINED_DENOISE",DEVICE_USED=0)

tz_train="$BASE/train/topaz"
jid_tz_train=$(submit e7_tz_train "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 48:00:00 \
  "$tz_train" "$ABLATION_ROOT/scripts/topaz_train.sbatch" "" \
  METHOD=topaz,STAGE=train,NGPU=1,EVEN_DIR="$TOPAZ_EVEN",ODD_DIR="$TOPAZ_ODD",DEVICE_USED=0)

# Denoise must read the trained checkpoint path written by the train job.
tz_tr="$BASE/denoise/topaz_trained"
mkdir -p "$tz_tr"
wrap="$tz_tr/run_denoise.sbatch"
cat > "$wrap" <<EOF
#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
set -euo pipefail
source "$ABLATION_ROOT/config.env"
MODEL=\$(cat "$tz_train/model_path.txt")
export ABLATION_ROOT OUTDIR="$tz_tr" EXPERIMENT="$EXP"
export METHOD=topaz STAGE=denoise NGPU=1 NCPU=$GPU_CPUS_DEFAULT
export SOURCE_USED="$MICS" MODEL_USED="\$MODEL" DEVICE_USED=0
exec bash "$ABLATION_ROOT/scripts/topaz_denoise.sbatch"
EOF
chmod +x "$wrap"
jid_tz_tr=$(sbatch --parsable --job-name=e7_tz_dn_tr --partition="$GPU_PARTITION" --gres="${GPU_GRES}:1" \
  --cpus-per-task="$GPU_CPUS_DEFAULT" --mem=490GB --time=24:00:00 --nodes=1 --ntasks=1 \
  --dependency="afterok:${jid_tz_train}" -o "$tz_tr/%x_%j.out" -e "$tz_tr/%x_%j.err" \
  --export=ALL,ABLATION_ROOT="$ABLATION_ROOT" "$wrap")
jid_tz_tr="${jid_tz_tr%%;*}"
echo "e7_tz_dn_tr=$jid_tz_tr" >> "$JOBS"

topaz_pick janni_pretrained "$JANNI_PRE" ""
topaz_pick janni_trained "$JANNI_TR" ""
topaz_pick partinet "$PN_MRC" "$jid_png"
topaz_pick topaz_pretrained "$tz_pre/denoised" "$jid_tz_pre"
topaz_pick topaz_trained "$tz_tr/denoised" "$jid_tz_tr"

cryolo_pick partinet "$PN_MRC" "$jid_png"
cryolo_pick topaz_pretrained "$tz_pre/denoised" "$jid_tz_pre"
cryolo_pick topaz_trained "$tz_tr/denoised" "$jid_tz_tr"

star1=$(partinet_pick janni_pretrained "$JANNI_PRE" "" "")
partinet_pick topaz_pretrained "$tz_pre/denoised" "$jid_tz_pre" "$star1" > /dev/null

cat "$JOBS"
echo "exp7 submitted; CryoSPARC arm: sbatch scripts/exp7_cs_watcher.sbatch"
