#!/bin/bash
# Submit all four experiments. Does not wait for jobs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "Downloading models if missing..."
bash "$ROOT/scripts/download_models.sh"
bash "$ROOT/scripts/submit_exp1.sh"
bash "$ROOT/scripts/submit_exp2.sh"
bash "$ROOT/scripts/submit_exp3.sh"
bash "$ROOT/scripts/submit_exp4.sh"
echo "All experiments submitted. After they finish:"
echo "  python3 $ROOT/scripts/summarize_timings.py"
