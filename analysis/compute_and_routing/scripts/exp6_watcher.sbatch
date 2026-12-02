#!/bin/bash
#SBATCH --job-name=e6_watcher
#SBATCH --partition=long
#SBATCH --time=10-00:00:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation/exp6_conf_sweep/watcher/%x_%j.log
# Drives exp6 end to end:
#   1. wait for the EMPIAR-10676 Globus re-download (2484 non-empty .tif, sizes stable)
#   2. exp6_cs.py upstream, then wait for W3 patch motion + CTF to complete
#   3. submit_exp6.sh, then wait for e6_star_sweep (denoise -> detect conf 0 -> STARs + scores)
#   4. exp6_cs.py chains, then wait for all 2D jobs and write exp6_cs.py status into the manifest
# Every stage is skipped if already done, so resubmitting after a failure resumes:
#   sbatch scripts/exp6_watcher.sbatch
# Must not be named *cryosparc*: run_on_master.sh finds the master job by that name.
set -uo pipefail

ABLATION_ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation
EXP="$ABLATION_ROOT/exp6_conf_sweep"
MOVIES=/vast/scratch/users/perera.m/v2_revisions_partinet/EMPIAR_10676/data/0706.apoF.1_set2
RUN_ON_MASTER=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/scripts/run_on_master.sh
N_MOVIES=2484
POLL=${POLL:-600}          # seconds between polls
STABLE_POLLS=${STABLE_POLLS:-3}  # unchanged count+bytes for this many polls => download finished
PICK_JOBS="$EXP/watcher/pick_jobs.env"
mkdir -p "$EXP/watcher"
cd "$ABLATION_ROOT"

log() { echo "[$(date '+%F %T')] $*"; }
die() { log "ERROR: $*"; log "fix the cause, then resubmit: sbatch scripts/exp6_watcher.sbatch"; exit 1; }

# exp6_cs.py on the live master. Strip this job's SLURM_* vars so `srun --jobid=<master>`
# does not inherit them; retry because the master may be briefly unreachable.
run_cs() {
  local i out
  for i in 1 2 3; do
    out=$(env $(compgen -e | grep '^SLURM_' | sed 's/^/-u /') \
      bash "$RUN_ON_MASTER" "$ABLATION_ROOT/scripts/exp6_cs.py" "$@" 2>&1) && { echo "$out"; return 0; }
    log "run_cs $* attempt $i failed: $(echo "$out" | tail -2 | tr '\n' ' ')" >&2
    sleep 60
  done
  echo "$out"
  return 1
}

manifest_has() {
  [[ -f "$EXP/cs_manifest.json" ]] && python3 -c "import json,sys; sys.exit(0 if sys.argv[2] in json.load(open(sys.argv[1]))['jobs'] else 1)" "$EXP/cs_manifest.json" "$1"
}

# Wait until every listed CryoSPARC job is completed. A failed/killed job is tolerated for
# BAD_POLLS consecutive polls so it can be cleared and requeued by hand (e.g. onto another lane).
BAD_POLLS=${BAD_POLLS:-3}
wait_cs() {
  local out bad pending nbad=0
  while true; do
    if out=$(run_cs jobstatus "$@"); then
      bad=$(echo "$out" | awk '$1=="STATUS" && ($4=="failed" || $4=="killed" || $4=="missing")')
      if [[ -n "$bad" ]]; then
        nbad=$((nbad + 1))
        [[ "$nbad" -ge "$BAD_POLLS" ]] && die "CryoSPARC job(s) not runnable for $nbad polls: $bad"
        log "CryoSPARC job(s) not runnable ($nbad/$BAD_POLLS, waiting for a manual requeue): $(echo $bad)"
        sleep "$POLL"
        continue
      fi
      nbad=0
      pending=$(echo "$out" | awk '$1=="STATUS" && $4!="completed" {printf "%s=%s ", $2, $4}')
      if [[ -z "$pending" ]]; then
        log "CryoSPARC jobs completed: $*"
        return 0
      fi
      log "waiting on CryoSPARC: $pending"
    else
      log "master unreachable; will retry (check squeue for the OOD cryosparc job)"
    fi
    sleep "$POLL"
  done
}

# ---- 1. download ---------------------------------------------------------------------------
stage_download() {
  local prev="" stable=0 n n0 bytes cur
  while true; do
    n=$(find "$MOVIES" -maxdepth 1 -name '*.tif' -size +1M | wc -l)
    n0=$(find "$MOVIES" -maxdepth 1 -name '*.tif' -size -1M | wc -l)
    bytes=$(find "$MOVIES" -maxdepth 1 -name '*.tif' -printf '%s\n' | awk '{s+=$1} END {print s+0}')
    cur="$n/$n0/$bytes"
    if [[ "$n" -eq "$N_MOVIES" && "$n0" -eq 0 && "$cur" == "$prev" ]]; then
      stable=$((stable + 1))
    else
      stable=0
    fi
    log "download: $n/$N_MOVIES non-empty, $n0 empty/partial, $((bytes / 1024**3)) GiB, stable $stable/$STABLE_POLLS"
    [[ "$stable" -ge "$STABLE_POLLS" ]] && { log "download complete"; return 0; }
    prev="$cur"
    sleep "$POLL"
  done
}

# ---- 2. CryoSPARC upstream ------------------------------------------------------------------
stage_upstream() {
  if ! manifest_has ctf; then
    log "creating + enqueueing W3 import/motion/CTF"
    run_cs upstream || die "exp6_cs.py upstream failed"
  else
    log "upstream jobs already in manifest; not recreating"
  fi
  wait_cs import_movies motion ctf
}

# ---- 3. PartiNet denoise -> detect -> STAR sweep --------------------------------------------
sacct_state() { sacct -j "$1" -X -n -o State 2>/dev/null | head -1 | awk '{print $1}'; }

stage_pick() {
  if [[ ! -f "$PICK_JOBS" ]]; then
    log "submitting submit_exp6.sh"
    local out
    out=$(env $(compgen -e | grep '^SLURM_' | sed 's/^/-u /') bash "$ABLATION_ROOT/scripts/submit_exp6.sh" 2>&1) \
      || die "submit_exp6.sh failed: $out"
    echo "$out"
    echo "$out" | tail -1 | tr ' ' '\n' > "$PICK_JOBS"
  else
    log "pick jobs already submitted: $(tr '\n' ' ' < "$PICK_JOBS")"
  fi
  # shellcheck source=/dev/null
  source "$PICK_JOBS"
  local j s
  while true; do
    for j in e6_pn_denoise e6_pn_detect e6_star_sweep; do
      s=$(sacct_state "${!j}")
      case "$s" in
        FAILED|CANCELLED*|TIMEOUT|OUT_OF_ME*|NODE_FAIL) die "$j (${!j}) is $s; see $EXP/*/${j}_${!j}.err" ;;
      esac
    done
    if squeue -h -j "$e6_star_sweep" -o '%r' 2>/dev/null | grep -q DependencyNeverSatisfied; then
      die "e6_star_sweep dependency never satisfied"
    fi
    s=$(sacct_state "$e6_star_sweep")
    [[ "$s" == COMPLETED ]] && { log "pick + scoring complete"; return 0; }
    log "pick jobs: denoise=$(sacct_state "$e6_pn_denoise") detect=$(sacct_state "$e6_pn_detect") sweep=${s:-PENDING}"
    sleep "$POLL"
  done
}

# ---- 4. per-threshold CryoSPARC chains -----------------------------------------------------
stage_chains() {
  [[ -f "$ABLATION_ROOT/results/exp6_conf_scores.csv" ]] || die "results/exp6_conf_scores.csv missing after sweep"
  if ! manifest_has class2d_0.70; then
    log "creating + enqueueing per-threshold chains"
    run_cs chains || die "exp6_cs.py chains failed"
  else
    log "chains already in manifest; not recreating"
  fi
  local keys=() t
  for t in 0.00 0.10 0.20 0.30 0.40 0.50 0.60 0.70; do keys+=("class2d_$t"); done
  wait_cs "${keys[@]}"
  run_cs status
}

# E6_WATCHER_LIB=1: define functions only (for testing)
[[ "${E6_WATCHER_LIB:-0}" == 1 ]] && return 0

log "exp6 watcher start on $(hostname), job ${SLURM_JOB_ID:-local}"
stage_download
stage_upstream
stage_pick
stage_chains
log "exp6 DONE. Scores: results/exp6_conf_scores.csv; figure: results/figures/exp6_conf_sweep.pdf; CS: P23 W3"
