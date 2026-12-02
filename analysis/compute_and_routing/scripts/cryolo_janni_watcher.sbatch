#!/bin/bash
#SBATCH --job-name=cy_janni_watcher
#SBATCH --partition=long
#SBATCH --time=10-00:00:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation/cryolo_janni_rerun/%x_%j.log
# Reruns crYOLO + JANNI (exp2, exp3) on the re-motion-corrected EMPIAR-10676 micrographs:
#   1. wait for exp6 to link all N_MICS 16-bit doseweighted MRCs into exp6_conf_sweep/inputs/micrographs
#   2. submit_cryolo_janni_rerun.sh with MIC_SOURCE set to that dir
#   3. wait for both detect jobs, then rescore_cryolo_janni.py into results/pick_scores.csv
set -uo pipefail

ABLATION_ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation
MICS="$ABLATION_ROOT/exp6_conf_sweep/inputs/micrographs"
OUT="$ABLATION_ROOT/cryolo_janni_rerun"
POLL=${POLL:-600}
# shellcheck source=/dev/null
source "$ABLATION_ROOT/config.env"
cd "$ABLATION_ROOT"

log() { echo "[$(date '+%F %T')] $*"; }

while true; do
  n=$(find "$MICS" -maxdepth 1 -name '*_patch_aligned_doseweighted.mrc' -xtype f 2>/dev/null | wc -l)
  [[ "$n" -eq "$N_MICS" ]] && break
  log "waiting for micrographs: $n/$N_MICS in $MICS"
  sleep "$POLL"
done
log "micrographs ready: $n"

MIC_SOURCE="$MICS" bash scripts/submit_cryolo_janni_rerun.sh | tee "$OUT/submit.log"
det_jobs=$(grep -oP 'detect=\K[0-9]+' "$OUT/submit.log" | paste -sd,)
[[ -n "$det_jobs" ]] || { log "ERROR: no detect job ids in submit.log"; exit 1; }
log "waiting for detect jobs $det_jobs"
while squeue -h -j "$det_jobs" 2>/dev/null | grep -q .; do
  sleep "$POLL"
done
sacct -j "$det_jobs" -X --format=JobID,JobName%14,State,Elapsed,ExitCode

module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cp results/pick_scores.csv "$OUT/pick_scores.before_rescore.csv"
python3 scripts/rescore_cryolo_janni.py
log "done"
