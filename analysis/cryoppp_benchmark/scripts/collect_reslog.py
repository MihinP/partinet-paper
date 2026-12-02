#!/usr/bin/env python3
"""Save every completed ResLog job's data and fit B-factors.

Reads the ResLog jobs from multiclass_reslog_manifest.json (2D route) plus EXTRA jobs,
pulls their stored outputs from <job>/gridfs_data (a pickled list of
{filename, data} records), and writes:

  reslog/<dataset>_<picker>_<route>_<reslogJob>/
      reslog_at_0143.tsv, reslog_at_05.tsv, area_under_fscs.tsv   (tables, as CryoSPARC wrote them)
      fsc_plots_<NNN>_halfN<N>.tsv                                (FSC curves per subset size)
      *.png / *.pdf                                               (CryoSPARC plots)
  reslog/reslog_summary.csv   one row per job: B-factor fits (1/d^2 vs ln N_total, B = 2/slope,
                              with 95% CI), resolution at max N, and resolution at the
                              dataset-common N (largest half-set N every picker reaches).
Jobs not completed yet are listed and skipped; rerun any time.
Run with any python that has numpy (e.g. envs/cryosegnet/bin/python -I).
"""
from __future__ import annotations

import csv
import io
import json
import pickle
from pathlib import Path

import numpy as np

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
OUT = ROOT / "reslog"
MASKS = ("fsc_tightmask", "fsc_noisesub", "fsc_loosemask")
# ResLog jobs outside the manifest: (dataset, picker, route, reslog job, refine job)
EXTRA = [("10017", "cryolo", "multiclass_class0", "J478", "J472")]


def records(job: str):
    path = PROJ / job / "gridfs_data" / "gridfsdata_0"
    with open(path, "rb") as f:
        return pickle.load(f)


def table(text: str):
    rows = [r.split("\t") for r in text.strip().splitlines()]
    hdr = rows[0]
    data = np.array([[float(x) for x in r] for r in rows[1:] if len(r) == len(hdr)])
    return hdr, data


def bfit(n_half, res):
    """1/d^2 = (2/B) ln(N_total) + c. Returns B and its 95% CI."""
    x = np.log(2 * n_half)
    y = 1.0 / res ** 2
    (s, _c), cov = np.polyfit(x, y, 1, cov=True)
    se = float(np.sqrt(cov[0, 0]))
    return 2 / s, 2 / (s + 1.96 * se), 2 / (s - 1.96 * se) if s - 1.96 * se > 0 else float("inf")


def res_at(n_half, res, n):
    """Resolution at half-set size n, interpolated linearly in (ln N, 1/d^2)."""
    if n < n_half.min() or n > n_half.max():
        return float("nan")
    y = np.interp(np.log(n), np.log(n_half), 1.0 / res ** 2)
    return float(1.0 / np.sqrt(y))


def job_status(job: str) -> str:
    try:
        return json.loads((PROJ / job / "job.json").read_text()).get("status", "?")
    except FileNotFoundError:
        return "missing"


def main() -> None:
    manifest = json.loads((ROOT / "multiclass_reslog_manifest.json").read_text())
    jobs = [(m["dataset"], m["picker"], "2D", m["reslog_2D"], m["refine_2D"]) for m in manifest.values()]
    jobs += EXTRA
    dedup = ROOT / "dedup_manifest.json"  # scripts/build_dedup_chains.py
    if dedup.exists():
        jobs += [(m["dataset"], m["picker"], "2D_dedup", m["reslog_2D_dedup"], m["refine_2D_dedup"])
                 for m in json.loads(dedup.read_text()).values()]
    OUT.mkdir(exist_ok=True)

    parsed, pending = [], []
    for ds, picker, route, rl, refine in jobs:
        if job_status(rl) != "completed" or not (PROJ / rl / "gridfs_data" / "gridfsdata_0").exists():
            pending.append(f"{ds}_{picker}_{route}_{rl}({job_status(rl)})")
            continue
        recs = records(rl)
        d = OUT / f"{ds}_{picker}_{route}_{rl}"
        d.mkdir(exist_ok=True)
        tabs, fsc_i = {}, 0
        for r in recs:
            name = r["filename"].removeprefix(f"{rl}_")
            data = r["data"]
            if name == "image.png" or name.endswith(".xml"):
                continue
            if name.startswith("fsc_plots"):
                stem, ext = name.rsplit(".", 1)
                if ext == "txt":
                    fsc_i += 1
                out_name = f"{stem}_{fsc_i:03d}.{ext}" if ext == "txt" else f"{stem}_{fsc_i + (ext == 'png' or ext == 'pdf'):03d}.{ext}"
            else:
                out_name = name.replace("reslog_plot_", "reslog_").replace(".txt", ".tsv")
            (d / out_name).write_bytes(data)
            if name.endswith(".txt") and not name.startswith("fsc_plots"):
                tabs[out_name] = table(data.decode())
        # name FSC curve files by their subset size
        hdr, t143 = tabs["reslog_at_0143.tsv"]
        for i, n in enumerate(t143[:, 0].astype(int), start=1):
            src = d / f"fsc_plots_{i:03d}.txt"
            if src.exists():
                src.rename(d / f"fsc_plots_{i:03d}_halfN{n}.tsv")
        parsed.append((ds, picker, route, rl, refine, hdr, t143))

    # dataset-common N: largest half-set N reached by every 2D-route picker of that dataset
    common = {}
    for ds, picker, route, rl, refine, hdr, t in parsed:
        if route == "2D":
            common[ds] = min(common.get(ds, np.inf), t[:, 0].max())

    rows = []
    for ds, picker, route, rl, refine, hdr, t in parsed:
        n = t[:, 0]
        row = {"dataset": ds, "picker": picker, "route": route, "reslog_job": rl, "refine_job": refine,
               "n_points": len(n), "max_half_N": int(n.max()), "common_half_N": int(common.get(ds, 0))}
        for m in MASKS:
            r = t[:, hdr.index(m)]
            b, lo, hi = bfit(n, r)
            tag = m.replace("fsc_", "")
            row[f"B_{tag}"] = round(b, 1)
            row[f"B_{tag}_ci95"] = f"{lo:.0f}-{hi:.0f}"
            row[f"res_maxN_{tag}"] = round(float(r[-1]), 3)
            row[f"res_commonN_{tag}"] = round(res_at(n, r, common.get(ds, np.nan)), 3)
        rows.append(row)
    rows.sort(key=lambda r: (r["dataset"], r["picker"], r["route"]))
    if rows:
        with open(OUT / "reslog_summary.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"saved {len(parsed)} ResLog jobs -> {OUT}")
    print(f"pending ({len(pending)}): {' '.join(pending)}")


if __name__ == "__main__":
    main()
