# Timing helpers. Source after config.env. Requires OUTDIR, EXPERIMENT, METHOD, STAGE.

init_run() {
  if [[ -z "${OUTDIR:-}" ]]; then
    echo "OUTDIR is not set" >&2
    return 1
  fi
  mkdir -p "$OUTDIR"
  : > "$OUTDIR/stages.jsonl"
  echo "===== job start $(date -Is) =====" | tee -a "$OUTDIR/run.log"
  echo "host=$(hostname) job=${SLURM_JOB_ID:-local} experiment=${EXPERIMENT:-} method=${METHOD:-} stage=${STAGE:-}" | tee -a "$OUTDIR/run.log"
  echo "ngpu=${NGPU:-0} ncpu=${NCPU:-0} outdir=$OUTDIR" | tee -a "$OUTDIR/run.log"
  echo "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-}" | tee -a "$OUTDIR/run.log"
  nvidia-smi -L 2>/dev/null | tee -a "$OUTDIR/run.log" || true
  trap finalize_timings EXIT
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

finalize_timings() {
  python3 "$ABLATION_ROOT/scripts/write_timings.py"
}

resolve_mic_dir() {
  local dir="$1"
  local n sub
  local matches=()
  n=$(find -L "$dir" -maxdepth 1 -type f \( -iname '*.mrc' -o -iname '*.png' -o -iname '*.jpg' \) 2>/dev/null | wc -l)
  if [[ "$n" -gt 0 ]]; then
    printf '%s\n' "$dir"
    return 0
  fi
  for sub in "$dir"/*; do
    [[ -d "$sub" ]] || continue
    n=$(find -L "$sub" -maxdepth 1 -type f \( -iname '*.mrc' -o -iname '*.png' -o -iname '*.jpg' \) 2>/dev/null | wc -l)
    if [[ "$n" -gt 0 ]]; then
      matches+=("$sub")
    fi
  done
  if [[ ${#matches[@]} -eq 1 ]]; then
    printf '%s\n' "${matches[0]}"
  else
    printf '%s\n' "$dir"
  fi
}

count_mics() {
  local dir="${1:-$SOURCE}"
  find -L "$dir" -maxdepth 1 -type f \( -iname '*.mrc' -o -iname '*.png' -o -iname '*.jpg' \) | wc -l
}

# If dir holds symlinks to MRCs, return the real directory Apptainer must bind
# (bind of the symlink dir alone leaves targets outside the container).
resolve_real_mic_dir() {
  local dir="$1"
  local sample
  sample=$(find -L "$dir" -maxdepth 1 -type f -iname '*.mrc' 2>/dev/null | head -n 1)
  if [[ -z "$sample" ]]; then
    printf '%s\n' "$dir"
    return 0
  fi
  if [[ -L "$dir/$(basename "$sample")" ]] || [[ -L "$sample" ]]; then
    # Prefer a path entry inside dir (may itself be a symlink)
    local entry="$dir/$(basename "$sample")"
    if [[ -L "$entry" ]]; then
      dirname "$(readlink -f "$entry")"
      return 0
    fi
  fi
  # Also handle when find -L gave a path that is already resolved
  local real
  real=$(readlink -f "$sample")
  if [[ "$(dirname "$real")" != "$(readlink -f "$dir")" ]]; then
    dirname "$real"
    return 0
  fi
  printf '%s\n' "$(readlink -f "$dir")"
}

gpu_id_csv() {
  local n="${1:-${NGPU:-1}}"
  seq -s, 0 $((n - 1))
}

gpu_id_spaces() {
  local n="${1:-${NGPU:-1}}"
  seq -s ' ' 0 $((n - 1))
}
