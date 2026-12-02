#!/bin/bash
#SBATCH --job-name=v2_archive
#SBATCH --partition=regular
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=04:00:00
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%j.out
# Archive the CryoPPP v2 replicate table, data, scripts and alignments (user-marked classes only) to project storage.
set -euo pipefail
SRC=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
DST=/vast/projects/revisions_partinet/cryoppp_v2_replicates_20261124
S=$SRC/v2_scoring
cd "$SRC"
mkdir -p "$DST"/{table,data/v2_scoring,data/processing,fsc_curves,fsc_curves_raw,alignments/gsfsc_lowpass,alignments/unfiltered,references,scripts}
cp -p cryoPPP_v2_replicates.pdf cryoPPP_v2_replicates.csv "$DST/table/"
cp -p *_v2_summary.csv *_v2_stats.csv *_v2_manifest.json v2_stats_all.csv dataset_reference.csv 10389_softmask_manifest.json "$DST/data/processing/"
cp -p "$S"/*.csv "$DST/data/v2_scoring/"
for d in phenix phenix_common fsc_out; do cp -rp "$S/$d" "$DST/data/v2_scoring/"; done
mkdir -p "$DST/data/v2_scoring/aligned_per_dataset" "$DST/data/v2_scoring/common_per_dataset"
cp -p "$S"/aligned/per_dataset/*.csv "$DST/data/v2_scoring/aligned_per_dataset/"
cp -p "$S"/common/per_dataset/*.csv "$DST/data/v2_scoring/common_per_dataset/"
cp -p "$S"/aligned/full/*_mask.mrc "$DST/alignments/"
# only the 105 user-marked jobs (v2_job_reference.csv); old auto-choice outputs are left behind
n=0
while IFS=, read -r ds picker ws job rest; do
  [ "$ds" = dataset ] && continue
  name="${ds}_${picker}_J${job}"
  cp -p "$S/aligned/$name.mrc" "$DST/alignments/gsfsc_lowpass/"
  cp -p "$S/aligned/full/$name.mrc" "$DST/alignments/unfiltered/"
  cp -p "$S/fsc_curves/$name.csv" "$DST/fsc_curves/"
  cp -p "$S/fsc_curves_raw/$name.npz" "$DST/fsc_curves_raw/"
  n=$((n+1))
done < "$S/v2_job_reference.csv"
# index restricted to the archived jobs
.venv/bin/python -I - "$S" "$DST" <<'PY'
import csv, sys
from pathlib import Path
S, D = Path(sys.argv[1]), Path(sys.argv[2])
keep = {f.stem for f in (D / "fsc_curves").glob("*.csv")}
rows = [r for r in csv.DictReader((S / "fsc_curves" / "index.csv").open()) if Path(r["file"]).stem in keep]
with (D / "fsc_curves" / "index.csv").open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("index rows", len(rows))
PY
cp -p references/* "$DST/references/"
cp -p "$S/ARCHIVE_README.md" "$DST/README.md"
cp -p scripts/*.py scripts/*.sh scripts/*.sbatch "$DST/scripts/" 2>/dev/null || true
echo "copied $n jobs"; du -sh "$DST"; find "$DST" -type f | wc -l
