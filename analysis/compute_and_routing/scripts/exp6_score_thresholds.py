#!/usr/bin/env python3
"""Score each exp6 STAR file (stars/partinet_conf_<t>.star) against the EMPIAR-10676 reference.

Coordinates are in the 5760x4092 frame, so no scaling is needed. Matching follows score_picks.py
(one-to-one pairs within 250 px).

    python3 scripts/exp6_score_thresholds.py [STAR_DIR] [CSV_OUT]
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
STAR_DIR = ROOT / "exp6_conf_sweep" / "stars"
CSV_OUT = ROOT / "results" / "exp6_conf_scores.csv"
NAME_RE = re.compile(r"partinet_conf_(\d+\.\d+)\.star$")
FIELDS = ["conf", "n_particles", "tp", "fp", "fn", "n_ref", "n_pred_mics_scored", "precision", "recall", "f1"]


def main() -> None:
    star_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else STAR_DIR
    csv_out = Path(sys.argv[2]) if len(sys.argv) > 2 else CSV_OUT

    spec = importlib.util.spec_from_file_location("score_picks", ROOT / "scripts" / "score_picks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    reference = mod.load_reference(mod.REF_STAR)

    stars = sorted((float(m.group(1)), p) for p in star_dir.glob("partinet_conf_*.star")
                   if (m := NAME_RE.search(p.name)))
    if not stars:
        raise SystemExit(f"no partinet_conf_*.star in {star_dir}")

    rows = []
    for conf, path in stars:
        pred = mod.load_named_star(path)
        res = mod.score(reference, pred)
        if res["n_pred_mics_scored"] == 0 and pred:
            raise SystemExit(f"{path.name}: no micrograph names match the reference; check mic_key()")
        res["conf"] = f"{conf:.2f}"
        res["n_particles"] = sum(len(v) for v in pred.values())
        for k in ("precision", "recall", "f1"):
            res[k] = mod.fmt(res[k])
        rows.append(res)
        print(f"conf>{conf:.2f} n={res['n_particles']} P={res['precision']} R={res['recall']} F1={res['f1']}")

    csv_out.parent.mkdir(parents=True, exist_ok=True)
    with csv_out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    best = max(rows, key=lambda r: float(r["f1"] or 0))
    print(f"wrote {csv_out}; best F1={best['f1']} at conf>{best['conf']}")


if __name__ == "__main__":
    main()
