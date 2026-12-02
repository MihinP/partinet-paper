#!/usr/bin/env python3
"""Re-score the crYOLO + JANNI runs and replace their rows in results/pick_scores.csv.

score_picks.py skips runs that are already in the CSV, and the other runs' pick
files are no longer on disk, so only these two rows are rewritten.

    python3 scripts/rescore_cryolo_janni.py
"""
from __future__ import annotations

import csv

from score_picks import OUT_CSV, REF_STAR, ROOT, fmt, load_cryolo_dir, load_reference, score

RUNS = {
    "cryolo_pretrained_denoise": ROOT / "exp2_pretrained_denoise/cryolo/detect/boxfiles/STAR",
    "cryolo_trained_denoise": ROOT / "exp3_trained_denoise/cryolo/detect/boxfiles/STAR",
}


def main() -> None:
    with OUT_CSV.open(newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)

    reference = load_reference(REF_STAR)
    for name, directory in RUNS.items():
        predictions = load_cryolo_dir(directory)
        n_all = sum(len(v) for v in predictions.values())
        result = score(reference, predictions)
        result["run"] = name
        result["n_particles"] = n_all
        print(
            f"{name}: predictions={n_all} mics={len(predictions)} "
            f"P={fmt(result['precision'])} R={fmt(result['recall'])} F1={fmt(result['f1'])} "
            f"mics_scored={result['n_pred_mics_scored']}"
        )
        new = {key: fmt(val) if isinstance(val, float) else val for key, val in result.items()}
        matches = [i for i, row in enumerate(rows) if row["run"] == name]
        if matches:
            rows[matches[0]] = new
        else:
            rows.append(new)

    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {OUT_CSV}")


if __name__ == "__main__":
    main()
