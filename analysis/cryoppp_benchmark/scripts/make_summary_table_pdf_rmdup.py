#!/usr/bin/env python3
"""Variant of the cryoPPP summary table: v1 (make_summary_table_pdf.py) unchanged except
  - the multi-class ab initio block is dropped,
  - a last block is added: particles rejected by Remove Duplicates (per-dataset minimum
    separation, run on the Select 2D output; rmdup_2D in dedup_manifest.json),
  - PartiNet 10389 in that block is set to 0: its duplicates came from PartiNet's IoU-only NMS
    keeping oversized boxes centred on normal ones (scripts/partinet_10389_bigbox_duplicates.py);
    that bug is fixed in PartiNet.
Writes cryoPPP_summary_rmdup.pdf and cryoPPP_summary_rmdup.csv (csv keeps the original count).
Run with .venv/bin/python. The dedup-chain table is make_summary_table_pdf_dedup.py.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_summary_table_pdf as t  # noqa: E402

ROOT = t.ROOT
t.OUT_PDF = ROOT / "cryoPPP_summary_rmdup.pdf"
OUT_CSV = ROOT / "cryoPPP_summary_rmdup.csv"
ZEROED = {("10389", "partinet")}


def main() -> None:
    data = t.collect()
    man = json.loads((ROOT / "dedup_manifest.json").read_text())
    for (ds, p), d in data.items():
        m = man[f"{ds}_{p}"]
        d["min_dist_A"] = m["min_dist_A"]
        d["rmdup_job"] = m["rmdup_2D"]
        d["rmdup_removed_original"] = t.out_count(m["rmdup_2D"], "particles_rejected")
        d["rmdup_removed"] = 0 if (ds, p) in ZEROED else d["rmdup_removed_original"]
    t.GROUPS = [g for g in t.GROUPS if g[1] != "multiclass_particles"] + [
        ("Duplicates removed\n(Remove Duplicates)", "rmdup_removed", t.thousands, None)]
    t.NOTES = [
        "Resolution: GS-FSC of the 2D-classification-route refinement. Map-model CC (0.143): resolution (Å) at which the "
        "map-model FSC crosses 0.143 (phenix.mtriage),",
        "map filtered to its GS-FSC. True duplicates removed: picks dropped by 2D classification as closer than 20 Å to "
        "another pick (excludes picks lost at extraction).",
        "B-factor: ResLog (B = 2/slope of 1/d² vs ln N), tight mask. Duplicates removed (Remove Duplicates): Select 2D "
        "particles rejected at a minimum separation of",
        "half the smallest model dimension (10017 45, 10081 50, 10093 90, 10345 30, 10389 80, 10532 35, 11056 30 Å); "
        "PartiNet 10389 shown as 0 after the fix to PartiNet's",
        "duplicate suppression (previously 58). Underlined: best per dataset (lowest Å / B-factor, most particles).",
    ]
    fields = ["dataset", "picker", "refine_job", "gsfsc_A", "map_model_fsc0143_A", "after_select_2D", "duplicates_removed",
              "B_factor", "min_dist_A", "rmdup_job", "rmdup_removed", "rmdup_removed_original"]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for ds in t.DATASETS:
            for p, _ in t.PICKERS:
                w.writerow({"dataset": ds, "picker": p, **data[(ds, p)]})
    t.draw(data)
    print(f"wrote {t.OUT_PDF} and {OUT_CSV}")


if __name__ == "__main__":
    main()
