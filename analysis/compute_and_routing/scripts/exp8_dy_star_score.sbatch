#!/bin/bash
# exp8: write a STAR per dy run at conf 0.1 (`partinet star`, keeps conf > 0.1), score, plot.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"

EXP="$ABLATION_ROOT/exp8_dy_sweep"
IMAGES="$ABLATION_ROOT/exp6_conf_sweep/denoise/denoised"
STARS="$EXP/stars"
mkdir -p "$STARS"

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cd "$PARTINET_REPO"

for d in "$EXP"/detect/dy_*; do
  dy="${d##*/dy_}"
  partinet star --labels "$d/run/labels" --images "$IMAGES" --output "$STARS/partinet_dy_${dy}.star" --conf 0.1
done

python3 "$ABLATION_ROOT/scripts/exp8_score_dy.py"
python3 "$ABLATION_ROOT/scripts/plot_exp8_dy_pr.py" || echo "plot_exp8_dy_pr.py failed; rerun it" >&2  # needs matplotlib (PartiNet env)
