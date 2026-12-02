#!/usr/bin/env python3
"""Job list for scoring the CryoPPP v2 best-class refines (one per picker x replicate).

Reads <ds>_v2_summary.csv; writes v2_scoring/v2_job_reference.csv in the dataset,picker,workspace,job
format score_map_correlations.py --jobs expects. picker is <picker>_<rep> so output names and the
scorers' (dataset, picker, job) keys stay unique per replicate; real picker/replicate kept as extra columns.
All 7 datasets (10345 and 10389 added 2026-11-24 at the user's request).
Class choice: v2_scoring/good_class_marking.csv good_job (user-marked target-complex class, 2026-11-24) when
present, else the lower-GS-FSC class (best_class). The auto list is kept as v2_job_reference_auto.csv.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = ["partinet_v2", "cryolo", "topaz", "cryosegnet", "cryotransformer"]
OUT = ROOT / "v2_scoring" / "v2_job_reference.csv"
MARK = ROOT / "v2_scoring" / "good_class_marking.csv"
good = {(r["dataset"], r["picker"], r["replicate"]): r["good_job"]
        for r in csv.DictReader(MARK.open()) if r["good_job"]} if MARK.is_file() else {}

rows = []
for ds in DATASETS:
    ws = json.loads((ROOT / f"{ds}_v2_manifest.json").read_text())["workspace"]
    summ = {(r["picker"], r["replicate"]): r for r in csv.DictReader((ROOT / f"{ds}_v2_summary.csv").open())}
    for pk in PICKERS:
        for rep in ("r1", "r2", "r3"):
            r = summ[(pk, rep)]
            if r["best_class"] == "":
                raise SystemExit(f"{ds} {pk} {rep}: no best class in summary")
            g = good.get((ds, pk, rep))
            if g == "none":
                raise SystemExit(f"{ds} {pk} {rep}: marked as no good class; handle before scoring")
            cls = r["best_class"] if g is None else ("0" if g == r["refine_class0"] else "1")
            assert g is None or g == r[f"refine_class{cls}"], (ds, pk, rep, g)
            job = r[f"refine_class{cls}"]
            rows.append({"dataset": ds, "picker": f"{pk}_{rep}", "workspace": ws, "job": job.lstrip("J"),
                         "picker_name": pk, "replicate": rep, "best_class": cls,
                         "gsfsc_A": r[f"class{cls}_gsfsc_A"], "particles": r[f"class{cls}_particles"],
                         "auto_class": r["best_class"]})
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"wrote {OUT} ({len(rows)} rows)")
