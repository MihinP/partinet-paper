#!/bin/bash
#SBATCH --job-name=e7_watcher
#SBATCH --partition=long
#SBATCH --time=10-00:00:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation/exp7_cross_denoise/watcher/%x_%j.log
# Drives the exp7 CryoSPARC arm and the final scoring:
#   1. cs_denoiser.py make (reuses the manifest UID), then wait for the denoiser to complete
#   2. link its 2484 denoised micrographs into exp7_cross_denoise/inputs/cryosparc
#   3. submit Topaz (SCALE_USED=2: input is already ~3.7x binned) and crYOLO picks on them
#   4. wait for every job in jobs.env (submit_exp7.sh + step 3), then rescore_runs.py
# Each stage is skipped if already done, so resubmitting resumes:
#   sbatch scripts/exp7_cs_watcher.sbatch
# Must not be named *cryosparc*: run_on_master.sh finds the master job by that name.
set -uo pipefail

ABLATION_ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation
EXP="$ABLATION_ROOT/exp7_cross_denoise"
RUN_ON_MASTER=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/scripts/run_on_master.sh
CS_INPUT="$EXP/inputs/cryosparc"
JOBS="$EXP/jobs.env"
POLL=${POLL:-600}
mkdir -p "$EXP/watcher"
cd "$ABLATION_ROOT"
# shellcheck source=/dev/null
source "$ABLATION_ROOT/config.env"

log() { echo "[$(date '+%F %T')] $*"; }
die() { log "ERROR: $*"; log "fix the cause, then resubmit: sbatch scripts/exp7_cs_watcher.sbatch"; exit 1; }

# cs_denoiser.py on the live master. Strip this job's SLURM_* vars so `srun --jobid=<master>`
# does not inherit them; retry because the master may be briefly unreachable.
run_cs() {
  local i out
  for i in 1 2 3; do
    out=$(env $(compgen -e | grep '^SLURM_' | sed 's/^/-u /') \
      bash "$RUN_ON_MASTER" "$ABLATION_ROOT/scripts/cs_denoiser.py" "$@" 2>&1) && { echo "$out"; return 0; }
    log "run_cs $* attempt $i failed: $(echo "$out" | tail -2 | tr '\n' ' ')" >&2
    sleep 60
  done
  echo "$out"
  return 1
}

# ---- 1. CryoSPARC denoiser -------------------------------------------------------------------
run_cs make || die "cs_denoiser.py make failed"
while true; do
  if out=$(run_cs jobstatus denoise); then
    s=$(echo "$out" | awk '$1=="STATUS" {print $4}')
    case "$s" in
      completed) log "CryoSPARC denoiser completed"; break ;;
      failed|killed|missing) die "CryoSPARC denoiser is $s: $out" ;;
      *) log "waiting on CryoSPARC denoiser: $s" ;;
    esac
  else
    log "master unreachable; will retry (check squeue for the OOD cryosparc job)"
  fi
  sleep "$POLL"
done

# ---- 2. link denoised micrographs ------------------------------------------------------------
if [[ "$(find -L "$CS_INPUT" -maxdepth 1 -name '*.mrc' -type f 2>/dev/null | wc -l)" -ne "$N_MICS" ]]; then
  job_dir=$(python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print(m['project_dir'] + '/' + m['jobs']['denoise'])" \
    "$EXP/cs_manifest.json")
  # The denoiser writes one MRC per exposure; pick the directory that holds N_MICS of them.
  src=$(find "$job_dir" -name '*.mrc' -printf '%h\n' | sort | uniq -c | awk -v n="$N_MICS" '$1==n {print $2; exit}')
  [[ -n "$src" ]] || die "no directory under $job_dir holds $N_MICS MRCs"
  mkdir -p "$CS_INPUT"
  find "$src" -maxdepth 1 -name '*.mrc' -exec ln -sf -t "$CS_INPUT" {} +
  log "linked $(find -L "$CS_INPUT" -maxdepth 1 -name '*.mrc' -type f | wc -l) micrographs from $src"
fi

# ---- 3. picks on CryoSPARC-denoised micrographs ----------------------------------------------
submit_pick() {  # name script extra_exports
  local name="$1" script="$2" extra="$3" out jid
  grep -q "^$name=" "$JOBS" 2>/dev/null && { log "$name already submitted"; return 0; }
  out="$EXP/picks/${name#e7_}"
  out="${out/\/tz_/\/topaz_}"
  out="${out/\/cy_/\/cryolo_}"
  mkdir -p "$out"
  jid=$(env $(compgen -e | grep '^SLURM_' | sed 's/^/-u /') sbatch --parsable \
    --job-name="$name" --partition="$GPU_PARTITION" --gres="${GPU_GRES}:1" \
    --cpus-per-task="$GPU_CPUS_DEFAULT" --mem="$GPU_MEM" --time=24:00:00 --nodes=1 --ntasks=1 \
    -o "$out/%x_%j.out" -e "$out/%x_%j.err" \
    --export=ALL,ABLATION_ROOT="$ABLATION_ROOT",OUTDIR="$out",NCPU="$GPU_CPUS_DEFAULT",EXPERIMENT=exp7_cross_denoise,SOURCE_USED="$CS_INPUT",NGPU=1,STAGE=detect,"$extra" \
    "$ABLATION_ROOT/scripts/$script") || die "sbatch $name failed"
  echo "$name=${jid%%;*}" >> "$JOBS"
  log "submitted $name=${jid%%;*} -> $out"
}
submit_pick e7_tz_cryosparc topaz_pick.sbatch "METHOD=topaz,SCALE_USED=2"
submit_pick e7_cy_cryosparc cryolo_predict.sbatch \
  "METHOD=cryolo,CONF_USED=$CRYOLO_CONF_JANNI,WEIGHT_USED=$CRYOLO_MODEL_JANNI,CRYOLO_OTF=0"

# ---- 4. wait for all exp7 jobs, then score --------------------------------------------------
ids=$(cut -d= -f2 "$JOBS" | paste -sd,)
while squeue -h -j "$ids" 2>/dev/null | grep -q .; do
  log "waiting on $(squeue -h -j "$ids" | wc -l) exp7 jobs"
  sleep "$POLL"
done
sacct -j "$ids" -X --format=JobID,JobName%22,State,Elapsed,ExitCode

module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cp results/pick_scores.csv "$EXP/watcher/pick_scores.before_rescore.csv"
python3 scripts/rescore_runs.py || die "rescore_runs.py failed"
log "done"
