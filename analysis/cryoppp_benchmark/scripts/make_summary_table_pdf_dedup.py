#!/usr/bin/env python3
"""Dedup variant of the cryoPPP summary table: the Remove-Duplicates chains (dedup_manifest.json).

Same layout as make_summary_table_pdf.py (v1), with every picker row taken from the
chains built by build_dedup_chains.py (minimum separation = half the smallest dimension
of the deposited model, shown as an extra header row):
  GS-FSC            dedup 2D-route refine
  map-model 0.143   correlations_dedup_gsfsc/fsc_out/correlations_fsc_dedup_<ds>.csv
  particles         dedup 2D-route refine (Select 2D -> Remove Duplicates)
  duplicates        2D classification at 20 A (extracted - after 2D class) + Remove Duplicates
                    on the Select 2D output
  B-factor          ResLog on the dedup refine (reslog/reslog_summary.csv, route 2D_dedup)
  multi-class       dedup multi-class route: particles in the hetero class whose refine
                    reaches the better GS-FSC
Writes cryoPPP_summary_dedup.pdf and cryoPPP_summary_dedup.csv. Run with .venv/bin/python.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_summary_table_pdf as t  # noqa: E402

ROOT = t.ROOT
t.OUT_PDF = ROOT / "cryoPPP_summary_dedup.pdf"
OUT_CSV = ROOT / "cryoPPP_summary_dedup.csv"
FSC_DIR = ROOT / "correlations_dedup_gsfsc" / "fsc_out"


def collect() -> dict:
    man = json.loads((ROOT / "dedup_manifest.json").read_text())
    summ = {(r["dataset"], r["picker"]): r for r in csv.DictReader(open(ROOT / "picker_2D_summary.csv"))}
    bfac = {(r["dataset"], r["picker"]): r for r in csv.DictReader(open(ROOT / "reslog" / "reslog_summary.csv"))
            if r["route"] == "2D_dedup"}
    mfsc = {}
    for ds in t.DATASETS:
        for r in csv.DictReader(open(FSC_DIR / f"correlations_fsc_dedup_{ds}.csv")):
            mfsc[(ds, r["picker"])] = float(r["d_fsc_model_0143"])
    data = {}
    for ds in t.DATASETS:
        for p, _ in t.PICKERS:
            m = man[f"{ds}_{p}"]
            if int(mfsc_job := next(r["job"] for r in csv.DictReader(open(FSC_DIR / f"correlations_fsc_dedup_{ds}.csv"))
                                    if r["picker"] == p)) != int(m["refine_2D_dedup"][1:]):
                raise SystemExit(f"{ds} {p}: scored job J{mfsc_job} != {m['refine_2D_dedup']}")
            classes = [(t.gsfsc(m[f"refine_MC_class{k}"]), t.out_count(m["hetero_MC"], f"particles_class_{k}"), k)
                       for k in (0, 1)]
            best = min(classes)
            rmdup_removed = t.out_count(m["rmdup_2D"], "particles_rejected")
            data[(ds, p)] = {
                "min_dist_A": m["min_dist_A"],
                "gsfsc_A": t.gsfsc(m["refine_2D_dedup"]),
                "map_model_fsc0143_A": mfsc[(ds, p)],
                "after_select_2D": t.out_count(m["refine_2D_dedup"], "particles"),
                "duplicates_removed": int(summ[(ds, p)]["duplicates_removed_2D"]) + rmdup_removed,
                "dup_removed_2Dclass_20A": int(summ[(ds, p)]["duplicates_removed_2D"]),
                "dup_removed_rmdup": rmdup_removed,
                "B_factor": float(bfac[(ds, p)]["B_tightmask"]),
                "multiclass_particles": best[1],
                "multiclass_class": best[2],
                "multiclass_gsfsc_A": best[0],
                "refine_job": m["refine_2D_dedup"],
                "reslog_job": m["reslog_2D_dedup"],
                "hetero_job": m["hetero_MC"],
            }
    return data


def main() -> None:
    data = collect()
    dists = [str(data[(ds, "partinet")]["min_dist_A"]) for ds in t.DATASETS]
    info = dict(t.INFO)
    info["Duplicate separation (Å)"] = dists
    t.INFO = info
    t.GROUPS = [
        ("Resolution\nGSFSC (Å)", "gsfsc_A", t.two_sig, "min"),
        ("Map-model CC\n(0.143) (Å)", "map_model_fsc0143_A", t.two_sig, "min"),
        ("No. of particles\nafter Select 2D +\nRemove Duplicates", "after_select_2D", t.thousands, "max"),
        ("True duplicates\nremoved", "duplicates_removed", t.thousands, None),
        ("B-factor (Å²)\nReslog slope", "B_factor", t.thousands, "min"),
        ("No. of particles\nafter multi-class\nab initio", "multiclass_particles", t.thousands, "max"),
    ]
    t.NOTES = [
        "Every row after Remove Duplicates at the separation shown (half the smallest dimension of the deposited "
        "model). Resolution: GS-FSC of the 2D-route refinement",
        "(Select 2D → Remove Duplicates → ab initio → refine). Map-model CC (0.143): resolution (Å) at which the "
        "map-model FSC crosses 0.143 (phenix.mtriage), map",
        "filtered to its GS-FSC. True duplicates removed: picks dropped by 2D classification (20 Å) plus Remove "
        "Duplicates on the Select 2D output; excludes edge losses.",
        "B-factor: ResLog (B = 2/slope of 1/d² vs ln N), tight mask. Multi-class ab initio: extract → Remove "
        "Duplicates → ab initio K=2 → hetero K=2; particles in the class",
        "whose refinement reaches the better GS-FSC. Underlined: best per dataset (lowest Å / B-factor, most particles).",
    ]
    fields = ["dataset", "picker", "min_dist_A", "refine_job", "gsfsc_A", "map_model_fsc0143_A", "after_select_2D",
              "duplicates_removed", "dup_removed_2Dclass_20A", "dup_removed_rmdup", "reslog_job", "B_factor",
              "hetero_job", "multiclass_class", "multiclass_gsfsc_A", "multiclass_particles"]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for ds in t.DATASETS:
            for p, _ in t.PICKERS:
                w.writerow({"dataset": ds, "picker": p, **data[(ds, p)]})
    t.draw(data)
    print(f"wrote {t.OUT_PDF} and {OUT_CSV}")


if __name__ == "__main__":
    main()
