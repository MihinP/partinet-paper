#!/usr/bin/env python3
"""Collect the v2_scoring.sbatch outputs: per-map table, mean +- SD over replicates, and an FSC-curve archive.

Writes (under --root, default v2_scoring/):
  v2_phenix_cc_per_map.csv   one row per replicate map
  v2_phenix_cc_stats.csv     per dataset x picker: mean, SD, n of each metric
  fsc_curves/<ds>_<picker>_<rep>_J<job>.csv   long format: curve,freq_invA,res_A,fsc
      curves: gsfsc_nomask / gsfsc_loosemask / gsfsc_tightmask / gsfsc_corrected (CryoSPARC half-map FSC,
      from job.json fsc_info_best), map_vs_emd (inside the shared reference mask), map_vs_model_masked /
      map_vs_model_unmasked (phenix.mtriage)
  fsc_curves/index.csv
"""
import argparse
import csv
import json
import statistics as st
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROJECT = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
METRICS = ["phenix_cc_mask", "phenix_cc_volume", "phenix_cc_peaks", "phenix_cc_box", "phenix_cc_map",
           "cc_map", "cc_model", "d_fsc_ref_0143", "d_fsc_model_05", "d_fsc_model_0143", "gsfsc_A", "particles"]
GSFSC_CURVES = {"fsc_nomask": "gsfsc_nomask", "fsc_loosemask": "gsfsc_loosemask",
                "fsc_tightmask": "gsfsc_tightmask", "fsc_noisesub": "gsfsc_corrected"}


def read(path):
    return list(csv.DictReader(open(path))) if path.is_file() else []


def gsfsc_curves(job):
    doc = json.loads((PROJECT / f"J{job}" / "job.json").read_text())
    for g in doc["output_result_groups"]:
        info = (g.get("latest_summary_stats") or {}).get("fsc_info_best")
        if g.get("name") == "volume" and info:
            n, ps = info["N"], info["psize"]
            out = {}
            for key, name in GSFSC_CURVES.items():
                c = np.asarray(info.get(key) or [], dtype=float)
                if len(c):
                    out[name] = (np.arange(len(c)) / (n * ps), c)
            return out, float(info["radwn_final_A"])
    raise RuntimeError(f"J{job}: no fsc_info_best")


def crossing_A(freq, fsc, t=0.143):
    for i in range(1, len(fsc)):
        if fsc[i] < t:
            return 1.0 / freq[i] if freq[i] > 0 else float("inf")
    return 1.0 / freq[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=ROOT / "v2_scoring")
    ap.add_argument("--jobs", type=Path, default=None)
    a = ap.parse_args()
    S = a.root
    jobs = read(a.jobs or S / "v2_job_reference.csv")
    key = lambda r: (r["dataset"], r["picker"], str(r["job"]))
    aligned, phenix, fsc = {}, {}, {}
    for ds in sorted({r["dataset"] for r in jobs}):
        aligned.update({key(r): r for r in read(S / "aligned" / "per_dataset" / f"aligned_{ds}.csv")})
        phenix.update({key(r): r for r in read(S / "phenix" / f"phenix_cc_{ds}.csv")})
        fsc.update({key(r): r for r in read(S / "fsc_out" / f"fsc_{ds}.csv")})

    cdir = S / "fsc_curves"
    cdir.mkdir(exist_ok=True)
    per_map, index, missing, gs_check = [], [], [], []
    for j in jobs:
        k = key(j)
        rec = {"dataset": j["dataset"], "picker": j["picker_name"], "replicate": j["replicate"], "job": j["job"],
               "best_class": j["best_class"], "gsfsc_A": j["gsfsc_A"], "particles": j["particles"]}
        for src, cols in ((aligned, ["hand", "hand_margin", "ambiguous", "cc_map", "cc_model"]),
                          (phenix, ["phenix_cc_map", "phenix_cc_mask", "phenix_cc_volume", "phenix_cc_peaks",
                                    "phenix_cc_box"]),
                          (fsc, ["d_fsc_ref_05", "d_fsc_ref_0143", "d_fsc_model_05", "d_fsc_model_05_unmasked",
                                 "d_fsc_model_0143"])):
            if k not in src:
                missing.append((k, cols[0]))
            rec.update({c: src.get(k, {}).get(c, "") for c in cols})
        per_map.append(rec)

        # FSC curve archive
        name = f"{j['dataset']}_{j['picker']}_J{j['job']}"
        curves, radwn = gsfsc_curves(j["job"])
        gs_check.append((name, radwn, crossing_A(*curves["gsfsc_corrected"]) if "gsfsc_corrected" in curves else None))
        raw = S / "fsc_curves_raw" / f"{name}.npz"
        if raw.is_file():
            z = np.load(raw)
            curves["map_vs_emd"] = (z["ref_freq"], z["ref_fsc"])
            curves["map_vs_model_masked"] = (z["model_masked"][:, 0], z["model_masked"][:, 1])
            curves["map_vs_model_unmasked"] = (z["model_unmasked"][:, 0], z["model_unmasked"][:, 1])
        else:
            missing.append((k, "fsc_curves_raw"))
        out = cdir / f"{name}.csv"
        with out.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["curve", "freq_invA", "res_A", "fsc"])
            for cname, (fr, c) in curves.items():
                for f_, v in zip(fr, c):
                    w.writerow([cname, f"{f_:.6f}", f"{1 / f_:.3f}" if f_ > 0 else "inf", f"{v:.5f}"])
        index.append({"dataset": j["dataset"], "picker": j["picker_name"], "replicate": j["replicate"],
                      "job": j["job"], "gsfsc_A": j["gsfsc_A"], "curves": ";".join(curves), "file": out.name})

    def write(path, rows):
        with path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write(S / "v2_phenix_cc_per_map.csv", per_map)
    write(cdir / "index.csv", index)
    stats = []
    for ds in dict.fromkeys(r["dataset"] for r in per_map):
        for pk in dict.fromkeys(r["picker"] for r in per_map):
            grp = [r for r in per_map if r["dataset"] == ds and r["picker"] == pk]
            if not grp:
                continue
            s = {"dataset": ds, "picker": pk}
            for m in METRICS:
                v = [float(r[m]) for r in grp if r.get(m) not in ("", None) and np.isfinite(float(r[m]))]
                s[f"{m}_mean"] = f"{st.mean(v):.4f}" if v else ""
                s[f"{m}_sd"] = f"{st.stdev(v):.4f}" if len(v) > 1 else ""
                s[f"{m}_n"] = len(v)
            s["hands"] = ",".join(r["hand"] for r in grp)
            s["ambiguous"] = ",".join(r["ambiguous"] for r in grp)
            stats.append(s)
    write(S / "v2_phenix_cc_stats.csv", stats)
    bad = [g for g in gs_check if g[2] is not None and abs(g[1] - g[2]) > 0.15 * g[1]]
    print(f"per-map rows {len(per_map)}, stats rows {len(stats)}, curve files {len(index)}")
    print(f"missing entries: {len(missing)} {missing[:5]}")
    print(f"GS-FSC curve check (corrected 0.143 crossing vs radwn_final_A, >15% off): {bad[:5] or 'all OK'}")


if __name__ == "__main__":
    main()
