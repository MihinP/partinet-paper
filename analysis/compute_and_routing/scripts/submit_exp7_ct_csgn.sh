#!/bin/bash
# CryoTransformer and CryoSegNet on the J99 micrographs (float32 copies), using the venvs from
# setup_ct_csgn_venvs.sh, then rescore at 250 px and 80 px. Usage: bash submit_exp7_ct_csgn.sh [dependency job id]
# Job ids go to exp7_cross_denoise/jobs_ct_csgn.env.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
export ABLATION_ROOT
EXP=exp7_cross_denoise
BASE="$ABLATION_ROOT/$EXP"
JOBS="$BASE/jobs_ct_csgn.env"
SRC="$BASE/inputs/raw_float32"
DEP="${1:-}"
: > "$JOBS"
ids=()
for tool in cryotransformer cryosegnet; do
  out="$BASE/picks/$tool"
  [[ ! -e "$out" ]] || { echo "$out exists; remove it first" >&2; exit 1; }
  mkdir -p "$out"
  extra=()
  [[ -z "$DEP" ]] || extra+=(--dependency="afterok:$DEP")
  jid=$(sbatch --parsable --job-name="e7_${tool}" --partition="$GPU_PARTITION" --gres="${GPU_GRES}:1" \
    --cpus-per-task="$GPU_CPUS_DEFAULT" --mem="$GPU_MEM" --time=48:00:00 --nodes=1 --ntasks=1 \
    -o "$out/%x_%j.out" -e "$out/%x_%j.err" "${extra[@]}" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$GPU_CPUS_DEFAULT",NGPU=1,EXPERIMENT="$EXP",METHOD="$tool",STAGE=detect,SOURCE_USED="$SRC",STAGE_ROOT="$BASE/inputs/stage",RUN_LABEL="$EXP" \
    "$ABLATION_ROOT/scripts/${tool}_detect.sbatch")
  jid="${jid%%;*}"
  echo "e7_${tool}=$jid" >> "$JOBS"
  ids+=("$jid")
done
# Serialise with any other rescore job still queued (they all rewrite the same CSVs).
prev=$(squeue -u "$USER" -h -n e7_rescore_raw -o %i | paste -sd:)
dep="afterany:${ids[0]}:${ids[1]}${prev:+:$prev}"
jid=$(sbatch --parsable --job-name=e7_rescore_ct_csgn --partition="$CPU_PARTITION" --cpus-per-task=4 --mem=32GB \
  --time=02:00:00 --nodes=1 --ntasks=1 -o "$BASE/watcher/%x_%j.out" -e "$BASE/watcher/%x_%j.err" --dependency="$dep" \
  --wrap="cd '$ABLATION_ROOT/scripts' && module load python/ && source '$PARTINET_ENV' && cp ../results/pick_scores.csv '$BASE/watcher/pick_scores.before_ct_csgn.csv' && python3 rescore_runs.py cryotransformer cryosegnet && SCORE_RADIUS=80 SCORE_CSV=../results/pick_scores_r80.csv python3 rescore_runs.py cryotransformer cryosegnet")
echo "e7_rescore_ct_csgn=${jid%%;*}" >> "$JOBS"
cat "$JOBS"
