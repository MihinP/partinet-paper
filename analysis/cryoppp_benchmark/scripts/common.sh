# Timing helpers. Source after config.env. Requires OUTDIR, METHOD, STAGE.

init_run() {
  if [[ -z "${OUTDIR:-}" ]]; then
    echo "OUTDIR is not set" >&2
    return 1
  fi
  mkdir -p "$OUTDIR"
  : > "$OUTDIR/stages.jsonl"
  echo "===== job start $(date -Is) =====" | tee -a "$OUTDIR/run.log"
  echo "host=$(hostname) job=${SLURM_JOB_ID:-local} method=${METHOD:-} stage=${STAGE:-} dataset=${DATASET:-}" | tee -a "$OUTDIR/run.log"
  echo "ngpu=${NGPU:-0} ncpu=${NCPU:-0} outdir=$OUTDIR" | tee -a "$OUTDIR/run.log"
  echo "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-}" | tee -a "$OUTDIR/run.log"
  nvidia-smi -L 2>/dev/null | tee -a "$OUTDIR/run.log" || true
}

time_run() {
  local stage="$1"
  shift
  if [[ $# -eq 0 ]]; then
    echo "time_run: missing command" >&2
    return 1
  fi
  local start end elapsed rc cmd_str cmd_short
  cmd_str=$(printf '%q ' "$@")
  if [[ ${#cmd_str} -gt 500 ]]; then
    cmd_short="${cmd_str:0:500} ... [truncated ${#cmd_str} chars]"
  else
    cmd_short="$cmd_str"
  fi
  start=$(date +%s.%N)
  echo "===== START $stage $(date -Is) =====" | tee -a "$OUTDIR/run.log"
  echo "CMD: $cmd_short" | tee -a "$OUTDIR/run.log"
  set +e
  "$@" > >(tee -a "$OUTDIR/run.log") 2> >(tee -a "$OUTDIR/run.log" >&2)
  rc=$?
  set -e
  end=$(date +%s.%N)
  elapsed=$(python3 -c "print('{:.3f}'.format(float('$end') - float('$start')))")
  echo "===== END $stage rc=$rc wall_seconds=$elapsed =====" | tee -a "$OUTDIR/run.log"
  TIME_RUN_CMD="$cmd_short" python3 - "$OUTDIR/stages.jsonl" "$stage" "$elapsed" "$rc" <<'PY'
import json, os, sys
path, stage, elapsed, rc = sys.argv[1:]
cmd = os.environ.get("TIME_RUN_CMD", "")
with open(path, "a") as f:
    f.write(json.dumps({
        "stage": stage,
        "wall_seconds": float(elapsed),
        "rc": int(rc),
        "command": cmd,
    }) + "\n")
PY
  return "$rc"
}
