#!/bin/bash
# exp7 follow-up:
#   1. trained Topaz denoise again, now through topaz_denoise_path.py (Topaz 0.3.11 ignored -m
#      checkpoint paths, so the first exp7 run and exp3 both used the pretrained unet), then
#      Topaz, crYOLO and PartiNet picks on it
#   2. PartiNet on the CryoSPARC J125 denoised micrographs, so the CryoSPARC column uses one denoiser run
#   3. rescore_runs.py on the affected runs once everything has finished
# Clear the old trained-Topaz outputs first (denoise/topaz_trained/denoised, picks/topaz_topaz_trained/processed):
# topaz_pick.sbatch reuses an existing processed/ dir.
# Job ids are written to exp7_cross_denoise/jobs_fix.env.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
EXP=exp7_cross_denoise
BASE="$ABLATION_ROOT/$EXP"
JOBS="$BASE/jobs_fix.env"

MICS="$ABLATION_ROOT/exp6_conf_sweep/inputs/micrographs"
CS_INPUT="$BASE/inputs/cryosparc"
tz_train="$BASE/train/topaz"
tz_tr="$BASE/denoise/topaz_trained"

[[ -s "$tz_train/model_path.txt" ]] || { echo "missing $tz_train/model_path.txt" >&2; exit 1; }
for d in "$tz_tr/denoised" "$BASE/picks/topaz_topaz_trained/processed"; do
  [[ ! -e "$d" ]] || { echo "remove stale $d first" >&2; exit 1; }
done
n=$(find -L "$CS_INPUT" -maxdepth 1 -name '*.mrc' -type f | wc -l)
[[ "$n" -eq "$N_MICS" ]] || { echo "expected $N_MICS micrographs in $CS_INPUT, found $n" >&2; exit 1; }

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

: > "$JOBS"
echo "=== exp7 fix: trained Topaz denoise + PartiNet on CryoSPARC J125 ==="

# Denoise must read the trained checkpoint path written by the train job.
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
jid_dn=$(sbatch --parsable --job-name=e7_tz_dn_tr --partition="$GPU_PARTITION" --gres="${GPU_GRES}:1" \
  --cpus-per-task="$GPU_CPUS_DEFAULT" --mem=490GB --time=24:00:00 --nodes=1 --ntasks=1 \
  -o "$tz_tr/%x_%j.out" -e "$tz_tr/%x_%j.err" --export=ALL,ABLATION_ROOT="$ABLATION_ROOT" "$wrap")
jid_dn="${jid_dn%%;*}"
echo "e7_tz_dn_tr=$jid_dn" >> "$JOBS"

jid_tz=$(submit e7_tz_topaz_trained "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$BASE/picks/topaz_topaz_trained" "$ABLATION_ROOT/scripts/topaz_pick.sbatch" "$jid_dn" \
  METHOD=topaz,STAGE=detect,NGPU=1,SOURCE_USED="$tz_tr/denoised")
jid_cy=$(submit e7_cy_topaz_trained "$GPU_PARTITION" "${GPU_GRES}:1" "$GPU_CPUS_DEFAULT" "$GPU_MEM" 24:00:00 \
  "$BASE/picks/cryolo_topaz_trained" "$ABLATION_ROOT/scripts/cryolo_predict.sbatch" "$jid_dn" \
  METHOD=cryolo,STAGE=detect,NGPU=1,SOURCE_USED="$tz_tr/denoised",CONF_USED="$CRYOLO_CONF_JANNI",WEIGHT_USED="$CRYOLO_MODEL_JANNI",CRYOLO_OTF=0)

# PartiNet: detect, then STAR export. The trained-Topaz star job also scores itself; the CryoSPARC one
# only exports (SCORE=0), and the two are serialised because scoring rewrites pick_scores.csv.
out="$BASE/picks/partinet_topaz_trained"
jid_pn=$(submit e7_pn_topaz_trained "$GPU_PARTITION" "${GPU_GRES}:4" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 \
  "$out" "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "$jid_dn" \
  METHOD=partinet,STAGE=detect,NGPU=4,SOURCE_USED="$tz_tr/denoised",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED")
jid_pn_star=$(submit e7_pn_star_topaz_trained "$CPU_PARTITION" "" 8 32GB 08:00:00 \
  "$out" "$ABLATION_ROOT/scripts/partinet_star_score.sbatch" "$jid_pn" \
  LABELS="$out/run/labels",IMAGES="$tz_tr/denoised",STAR_OUT="$out/partinet_particles.star",RUN_NAME=partinet_topaz_trained_gpu4)

out="$BASE/picks/partinet_cryosparc"
jid_pn_cs=$(submit e7_pn_cryosparc "$GPU_PARTITION" "${GPU_GRES}:4" "$PARTINET_GPU_CPUS" "$GPU_MEM" 24:00:00 \
  "$out" "$ABLATION_ROOT/scripts/partinet_detect.sbatch" "" \
  METHOD=partinet,STAGE=detect,NGPU=4,SOURCE_USED="$CS_INPUT",WEIGHT_USED="$PARTINET_WEIGHT_DENOISED")
jid_pn_cs_star=$(submit e7_pn_star_cryosparc "$CPU_PARTITION" "" 8 32GB 08:00:00 \
  "$out" "$ABLATION_ROOT/scripts/partinet_star_score.sbatch" "${jid_pn_cs}:${jid_pn_star}" \
  LABELS="$out/run/labels",IMAGES="$CS_INPUT",STAR_OUT="$out/partinet_particles.star",RUN_NAME=partinet_cryosparc_j125_gpu4,SCORE=0)

# Final rescore after every pick has ended (afterany, so one failure does not block the others).
mkdir -p "$BASE/watcher"
jid_score=$(sbatch --parsable --job-name=e7_rescore_fix --partition="$CPU_PARTITION" --cpus-per-task=4 --mem=32GB \
  --time=02:00:00 --nodes=1 --ntasks=1 -o "$BASE/watcher/%x_%j.out" -e "$BASE/watcher/%x_%j.err" \
  --dependency="afterany:${jid_tz}:${jid_cy}:${jid_pn_star}:${jid_pn_cs_star}" \
  --wrap="cd '$ABLATION_ROOT' && module load python/ && source '$PARTINET_ENV' && cp results/pick_scores.csv '$BASE/watcher/pick_scores.before_fix.csv' && python3 scripts/rescore_runs.py topaz_topaz_trained cryolo_topaz_trained partinet_topaz_trained_gpu4 partinet_cryosparc_j125_gpu4")
jid_score="${jid_score%%;*}"
echo "e7_rescore_fix=$jid_score" >> "$JOBS"

cat "$JOBS"
