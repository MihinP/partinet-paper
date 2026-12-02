#!/bin/bash
# Reruns for grid cells whose pick files were purged on 2026-11-11 and so could not be rescored after the
# reference y-flip fix (2026-11-16): PartiNet / crYOLO / Topaz on raw J99 micrographs, and PartiNet on
# trained-JANNI micrographs. Same settings as exp1 / exp5. CryoTransformer and CryoSegNet cannot be rerun
# (containers and weights purged).
# Job ids go to exp7_cross_denoise/jobs_raw.env. The last job rescores at 250 px (pick_scores.csv) and
# 80 px (pick_scores_r80.csv).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
EXP=exp7_cross_denoise
BASE="$ABLATION_ROOT/$EXP"
PICKS="$BASE/picks"
JOBS="$BASE/jobs_raw.env"
MICS="$ABLATION_ROOT/exp6_conf_sweep/inputs/micrographs"
JANNI_TR="$ABLATION_ROOT/exp3_trained_denoise/cryolo/janni_denoise/denoised/input_float32"

for d in "$MICS" "$JANNI_TR"; do
  n=$(find -L "$d" -maxdepth 1 -name '*.mrc' -type f | wc -l)
  [[ "$n" -eq "$N_MICS" ]] || { echo "expected $N_MICS micrographs in $d, found $n" >&2; exit 1; }
done
for d in partinet_raw cryolo_raw topaz_raw partinet_janni_trained; do
  [[ ! -e "$PICKS/$d" ]] || { echo "$PICKS/$d exists; remove it first" >&2; exit 1; }
done

submit() {
  local name="$1" part="$2" gres="$3" ncpu="$4" mem="$5" time="$6" out="$7" script="$8" dep="$9"
  shift 9
  mkdir -p "$out"
  local extra=()
  [[ -z "$gres" ]] || extra+=(--gres="$gres")
  [[ -z "$dep" ]] || extra+=(--dependency="afterok:${dep}")
  local jid
  jid=$(sbatch --parsable --job-name="$name" --partition="$part" --cpus-per-task="$ncpu" --mem="$mem" \
    --time="$time" --nodes=1 --ntasks=1 -o "$out/%x_%j.out" -e "$out/%x_%j.err" "${extra[@]}" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$ncpu",EXPERIMENT="$EXP","$@" \
    "$script")
  jid="${jid%%;*}"
  echo "$name=$jid" >> "$JOBS"
  echo "$jid"
}

: > "$JOBS"
G1="${GPU_GRES}:1"
G4="${GPU_GRES}:4"

jid_cy=$(submit e7_cy_raw "$GPU_PARTITION" "$G1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 "$PICKS/cryolo_raw" \
  "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "" \
  METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$MICS",CONF_USED="$CRYOLO_CONF_RAW",WEIGHT_USED="$CRYOLO_MODEL_RAW",CRYOLO_OTF=1)
jid_tz=$(submit e7_tz_raw "$GPU_PARTITION" "$G1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 "$PICKS/topaz_raw" \
  "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "" \
  METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$MICS")

# PartiNet: detect, then STAR export only (SCORE=0); rescoring happens in the final job.
pn_jobs=()
for spec in "partinet_raw:$MICS:$PARTINET_WEIGHT_RAW" "partinet_janni_trained:$JANNI_TR:$PARTINET_WEIGHT_DENOISED"; do
  IFS=: read -r name src weight <<< "$spec"
  out="$PICKS/$name"
  jid=$(submit "e7_${name}" "$GPU_PARTITION" "$G4" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 "$out" \
    "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "" \
    METHOD=partinet,STAGE=detect,NGPU=4,SOURCE_USED="$src",WEIGHT_USED="$weight")
  pn_jobs+=("$(submit "e7_star_${name}" "$CPU_PARTITION" "" 8 32GB 08:00:00 "$out" \
    "$ABLATION_ROOT/scripts/partinet_star_score.sbatch" "$jid" \
    LABELS="$out/run/labels",IMAGES="$src",STAR_OUT="$out/partinet_particles.star",RUN_NAME="${name}_gpu4",SCORE=0)")
done

runs="partinet_raw_gpu4 cryolo_raw topaz_raw partinet_janni_trained_gpu4"
mkdir -p "$BASE/watcher"
jid_score=$(sbatch --parsable --job-name=e7_rescore_raw --partition="$CPU_PARTITION" --cpus-per-task=4 --mem=32GB \
  --time=02:00:00 --nodes=1 --ntasks=1 -o "$BASE/watcher/%x_%j.out" -e "$BASE/watcher/%x_%j.err" \
  --dependency="afterany:${jid_cy}:${jid_tz}:${pn_jobs[0]}:${pn_jobs[1]}" \
  --wrap="cd '$ABLATION_ROOT/scripts' && module load python/ && source '$PARTINET_ENV' && cp ../results/pick_scores.csv '$BASE/watcher/pick_scores.before_raw.csv' && python3 rescore_runs.py $runs && SCORE_RADIUS=80 SCORE_CSV=../results/pick_scores_r80.csv python3 rescore_runs.py")
echo "e7_rescore_raw=${jid_score%%;*}" >> "$JOBS"
cat "$JOBS"
