#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32GB
#SBATCH --time=08:00:00
#SBATCH --partition=regular
# STAR export for the EMAN2-PNG PartiNet run, then append precision/recall/F1.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"

LABELS="${LABELS:?}"
IMAGES="${IMAGES:?}"
STAR_OUT="${STAR_OUT:?}"
RUN_NAME="${RUN_NAME:-partinet_raw_gpu4_eman_png}"

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cd "$PARTINET_REPO"

partinet star \
  --labels "$LABELS" \
  --images "$IMAGES" \
  --output "$STAR_OUT" \
  --conf 0.1

# SCORE=0: STAR export only (binned input is scored with rescaling by rescore_runs.py).
[[ "${SCORE:-1}" == 1 ]] || exit 0

python3 - "$STAR_OUT" "$RUN_NAME" "$ABLATION_ROOT/scripts/score_picks.py" "$ABLATION_ROOT/results/pick_scores.csv" << 'PY'
import csv
import importlib.util
import sys
from pathlib import Path

import numpy as np

star_out, run_name, score_py, csv_path = sys.argv[1:]
spec = importlib.util.spec_from_file_location("score_picks", score_py)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

reference = mod.load_reference(mod.REF_STAR)
predictions = mod.load_named_star(Path(star_out))
result = mod.score(reference, predictions)
n_particles = sum(len(v) for v in predictions.values())
result["run"] = run_name
result["n_particles"] = n_particles

fields = [
    "run", "tp", "fp", "fn", "n_pred", "n_ref", "n_ref_mics",
    "n_pred_mics_scored", "precision", "recall", "f1", "n_particles",
]
path = Path(csv_path)
rows = []
if path.is_file():
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        old_fields = reader.fieldnames or []
        for row in reader:
            if row.get("run") == run_name:
                continue
            rows.append(row)
        for name in old_fields:
            if name not in fields:
                fields.append(name)
else:
    path.parent.mkdir(parents=True, exist_ok=True)

def cell(key):
    value = result.get(key, "")
    if key in {"precision", "recall", "f1"}:
        return mod.fmt(value)
    if isinstance(value, float) and np.isnan(value):
        return ""
    return value

with path.open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    writer.writerow({key: cell(key) for key in fields})

print(
    f"particles={n_particles} tp={result['tp']} fp={result['fp']} fn={result['fn']} "
    f"P={mod.fmt(result['precision'])} R={mod.fmt(result['recall'])} F1={mod.fmt(result['f1'])}"
)
print(f"appended {run_name} to {path}")
PY
