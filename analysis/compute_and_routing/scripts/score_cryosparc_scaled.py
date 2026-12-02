#!/usr/bin/env python3
"""Score CryoSPARC J83 predictions with coordinate scaling to match reference.

CryoSPARC J83 micrographs are downsampled from 5760x4092 to 1549x1100.
Coordinates are scaled per axis by the dimension ratio to match the reference.

Usage: score_cryosparc_scaled.py [STAR_IN] [RUN_NAME] [CSV_OUT]
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import numpy as np

# Configuration
ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
SCORE_PY = ROOT / "scripts" / "score_picks.py"
STAR_IN = ROOT / "exp5_denoise_pick/cryosparc/partinet_particles.star"
CSV_OUT = ROOT / "results" / "pick_scores.csv"
RUN_NAME = "partinet_cryosparc_gpu4"
SCALE_X = 5760 / 1549
SCALE_Y = 4092 / 1100


def main() -> None:
    star_in = Path(sys.argv[1]) if len(sys.argv) > 1 else STAR_IN
    run_name = sys.argv[2] if len(sys.argv) > 2 else RUN_NAME
    csv_out = Path(sys.argv[3]) if len(sys.argv) > 3 else CSV_OUT

    print(f"Loading score_picks from {SCORE_PY}", flush=True)
    spec = importlib.util.spec_from_file_location("score_picks", SCORE_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    print(f"Loading reference from {mod.REF_STAR}", flush=True)
    reference = mod.load_reference(mod.REF_STAR)
    n_ref = sum(len(v) for v in reference.values())
    print(f"Reference particles={n_ref} micrographs={len(reference)}", flush=True)

    print(f"Loading predictions from {star_in}", flush=True)
    predictions = mod.load_named_star(star_in)
    n_pred_before = sum(len(v) for v in predictions.values())
    print(f"Predictions (before scaling) particles={n_pred_before} micrographs={len(predictions)}", flush=True)

    # Scale coordinates
    print(f"Scaling coordinates by x={SCALE_X:.4f} y={SCALE_Y:.4f}", flush=True)
    for key in predictions:
        predictions[key] = predictions[key] * np.array([SCALE_X, SCALE_Y])
    n_pred_after = sum(len(v) for v in predictions.values())
    print(f"Predictions (after scaling) particles={n_pred_after} micrographs={len(predictions)}", flush=True)

    # Score
    print("Scoring predictions against reference", flush=True)
    result = mod.score(reference, predictions)
    if result["n_pred_mics_scored"] == 0:
        raise SystemExit(
            "no prediction micrograph names match the reference; check mic_key() in score_picks.py"
        )
    result["run"] = run_name
    result["n_particles"] = n_pred_after

    # Append to CSV
    fields = [
        "run", "tp", "fp", "fn", "n_pred", "n_ref", "n_ref_mics",
        "n_pred_mics_scored", "precision", "recall", "f1", "n_particles",
    ]

    rows = []
    if csv_out.is_file():
        with csv_out.open(newline="") as handle:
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
        csv_out.parent.mkdir(parents=True, exist_ok=True)

    def cell(key):
        value = result.get(key, "")
        if key in {"precision", "recall", "f1"}:
            return mod.fmt(value)
        if isinstance(value, float) and np.isnan(value):
            return ""
        return value

    with csv_out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
        writer.writerow({key: cell(key) for key in fields})

    print(
        f"particles={n_pred_after} tp={result['tp']} fp={result['fp']} fn={result['fn']} "
        f"P={mod.fmt(result['precision'])} R={mod.fmt(result['recall'])} F1={mod.fmt(result['f1'])} "
        f"mics_scored={result['n_pred_mics_scored']}",
        flush=True,
    )
    print(f"appended {run_name} to {csv_out}", flush=True)


if __name__ == "__main__":
    main()
