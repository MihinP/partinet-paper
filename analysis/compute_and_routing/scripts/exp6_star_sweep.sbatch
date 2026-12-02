#!/bin/bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32GB
#SBATCH --time=08:00:00
#SBATCH --partition=regular
# exp6: threshold the conf-0 PartiNet labels at 0, 0.05, ..., 0.95 with `partinet star`
# (keeps conf > t), then score each STAR file and plot P/R/F1 against the threshold.
set -euo pipefail
# shellcheck source=/dev/null
source "${ABLATION_ROOT:?}/config.env"

EXP="$ABLATION_ROOT/exp6_conf_sweep"
LABELS="$EXP/detect/run/labels"
IMAGES="$EXP/denoise/denoised"
STARS="$EXP/stars"
mkdir -p "$STARS"

n_labels=$(find "$LABELS" -maxdepth 1 -name '*.txt' | wc -l)
echo "label files: $n_labels"

module purge
module load python/
# shellcheck source=/dev/null
source "$PARTINET_ENV"
cd "$PARTINET_REPO"

for t in $(seq -f '%.2f' 0 0.05 0.95); do
  partinet star --labels "$LABELS" --images "$IMAGES" --output "$STARS/partinet_conf_${t}.star" --conf "$t"
done

python3 "$ABLATION_ROOT/scripts/exp6_score_thresholds.py" "$STARS" "$ABLATION_ROOT/results/exp6_conf_scores.csv"
python3 "$ABLATION_ROOT/scripts/plot_exp6.py" || echo "plot_exp6.py failed; rerun it on a node with matplotlib" >&2
python3 "$ABLATION_ROOT/scripts/plot_exp6_pr.py" || echo "plot_exp6_pr.py failed" >&2
