#!/usr/bin/env python3
"""Collect the ResLog jobs on the 105 good-class v2 refines (v2_scoring/v2_reslog_manifest.csv).

Same parsing and B-factor fit as collect_reslog.py (1/d^2 vs ln N_total, B = 2/slope, 95% CI). Writes
  v2_scoring/reslog/<ds>_<picker>_<rep>_<reslogJob>/   CryoSPARC tables (reslog_at_0143/05.tsv, area_under_fscs.tsv),
                                                       FSC curves per subset size, plots
  v2_scoring/reslog/v2_reslog_per_map.csv   one row per job: B (tight/noisesub/loose) + CI, resolution at max N and at
                                            the dataset-common N (largest half-set N reached by all 15 maps)
  v2_scoring/reslog/v2_reslog_stats.csv     dataset x picker mean/SD (n=3)
Run: .venv/bin/python -I scripts/collect_v2_reslog.py
"""
import csv
import statistics as st
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_reslog as cr  # noqa: E402

ROOT = cr.ROOT
OUT = ROOT / "v2_scoring" / "reslog"


def save_job(rl: str, d: Path):
    d.mkdir(parents=True, exist_ok=True)
    tabs, fsc_i = {}, 0
    for r in cr.records(rl):
        name, data = r["filename"].removeprefix(f"{rl}_"), r["data"]
        if name == "image.png" or name.endswith(".xml"):
            continue
        if name.startswith("fsc_plots"):
            stem, ext = name.rsplit(".", 1)
            if ext == "txt":
                fsc_i += 1
            out_name = f"{stem}_{fsc_i:03d}.{ext}" if ext == "txt" else f"{stem}_{fsc_i + 1:03d}.{ext}"
        else:
            out_name = name.replace("reslog_plot_", "reslog_").replace(".txt", ".tsv")
        (d / out_name).write_bytes(data)
        if name.endswith(".txt") and not name.startswith("fsc_plots"):
            tabs[out_name] = cr.table(data.decode())
    hdr, t = tabs["reslog_at_0143.tsv"]
    for i, n in enumerate(t[:, 0].astype(int), start=1):
        src = d / f"fsc_plots_{i:03d}.txt"
        if src.exists():
            src.rename(d / f"fsc_plots_{i:03d}_halfN{n}.tsv")
    return hdr, t


def main():
    man = list(csv.DictReader((ROOT / "v2_scoring" / "v2_reslog_manifest.csv").open()))
    parsed = []
    for m in man:
        rl = m["reslog_job"]
        assert cr.job_status(rl) == "completed", rl
        hdr, t = save_job(rl, OUT / f"{m['dataset']}_{m['picker']}_{m['replicate']}_{rl}")
        parsed.append((m, hdr, t))
    common = {}
    for m, _, t in parsed:
        common[m["dataset"]] = min(common.get(m["dataset"], np.inf), t[:, 0].max())
    rows = []
    for m, hdr, t in parsed:
        n = t[:, 0]
        row = {**{k: m[k] for k in ("dataset", "picker", "replicate", "refine_job", "reslog_job")},
               "n_points": len(n), "max_half_N": int(n.max()), "common_half_N": int(common[m["dataset"]])}
        for mk in cr.MASKS:
            r = t[:, hdr.index(mk)]
            b, lo, hi = cr.bfit(n, r)
            tag = mk.replace("fsc_", "")
            row[f"B_{tag}"] = round(b, 1)
            row[f"B_{tag}_ci95"] = f"{lo:.0f}-{hi:.0f}"
            # Stagg et al. 2014 reading: slope ~ data quality (B), y-intercept ~ alignment/classification accuracy.
            # Same line as bfit: 1/d^2 = slope * ln(N_total) + c; c = intercept (1/A^2 at N_total = 1).
            slope, c = np.polyfit(np.log(2 * n), 1.0 / r ** 2, 1)
            row[f"intercept_{tag}_invA2"] = round(float(c), 5)
            row[f"res_fit_N10k_{tag}"] = round(float(1 / np.sqrt(slope * np.log(1e4) + c)), 3)
            row[f"res_maxN_{tag}"] = round(float(r[-1]), 3)
            row[f"res_commonN_{tag}"] = round(cr.res_at(n, r, common[m["dataset"]]), 3)
        rows.append(row)
    with (OUT / "v2_reslog_per_map.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    keys = ["intercept_tightmask_invA2", "res_fit_N10k_tightmask", "B_tightmask", "B_noisesub", "res_maxN_noisesub", "res_commonN_noisesub", "res_commonN_tightmask"]
    srows = []
    for ds in dict.fromkeys(r["dataset"] for r in rows):
        for pk in dict.fromkeys(r["picker"] for r in rows):
            g = [r for r in rows if r["dataset"] == ds and r["picker"] == pk]
            s = {"dataset": ds, "picker": pk, "n": len(g), "common_half_N": g[0]["common_half_N"]}
            for k in keys:
                v = [float(r[k]) for r in g]
                nd = 5 if k.startswith("intercept") else 2
                s[f"{k}_mean"] = round(st.mean(v), nd); s[f"{k}_sd"] = round(st.stdev(v), nd)
            srows.append(s)
    with (OUT / "v2_reslog_stats.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(srows[0])); w.writeheader(); w.writerows(srows)
    print(f"saved {len(parsed)} -> {OUT}")


if __name__ == "__main__":
    main()
