#!/bin/bash
#SBATCH --job-name=picker_cc_merge
#SBATCH --partition=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2GB
#SBATCH --time=00:10:00
# Concatenate the per-dataset CSVs from correlations_dataset.sbatch.
set -euo pipefail

ROOT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation
cd "$ROOT"
export PYTHONNOUSERSITE=1

"$ROOT/.venv/bin/python" - <<'PY'
import csv
from pathlib import Path

root = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
order = [row["EMPIAR"] for row in csv.DictReader((root / "dataset_reference.csv").open())]
outputs = {
    "correlations.csv": root / "correlations/per_dataset/correlations_{ds}.csv",
    "correlations_gsfsc.csv": root / "correlations_gsfsc/per_dataset/correlations_gsfsc_{ds}.csv",
    "correlations_phenix.csv": root / "correlations_out/per_dataset/correlations_phenix_{ds}.csv",
    "correlations_phenix_gsfsc.csv": root / "correlations_out/per_dataset/correlations_phenix_gsfsc_{ds}.csv",
    "correlations_fsc.csv": root / "correlations_out/per_dataset/correlations_fsc_{ds}.csv",
}
for name, pattern in outputs.items():
    rows, fields = [], None
    for ds in order:
        with Path(str(pattern).format(ds=ds)).open() as handle:
            reader = csv.DictReader(handle)
            fields = fields or reader.fieldnames
            rows.extend(reader)
    with (root / name).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: {len(rows)} rows")

# fsc_0143.csv and map_model_fsc.csv are column subsets of correlations_fsc.csv
fsc = list(csv.DictReader((root / "correlations_fsc.csv").open()))
derived = {
    "fsc_0143.csv": {"map_map_fsc_0143": "d_fsc_ref_0143", "map_model_fsc_0143": "d_fsc_model_0143"},
    "map_model_fsc.csv": {"map_model_fsc_05": "d_fsc_model_05", "map_model_fsc_0143": "d_fsc_model_0143"},
}
for name, cols in derived.items():
    fields = ["dataset", "picker", "job", "gsfsc", "hand", *cols]
    with (root / name).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for r in fsc:
            writer.writerow({**{k: r[k] for k in fields[:5]}, **{new: r[old] for new, old in cols.items()}})
    print(f"{name}: {len(fsc)} rows")
PY

"$ROOT/.venv/bin/python" scripts/plot_map_model_fsc.py
