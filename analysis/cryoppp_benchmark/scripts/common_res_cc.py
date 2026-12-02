#!/usr/bin/env python3
"""Common-resolution phenix CC for the v2 maps (reuses the v2_scoring alignments).

Per dataset, the common resolution is the WORST (largest) GS-FSC among its 15 maps, so every map is
compared with the model at the same resolution (CC at each map's own GS-FSC penalises the better maps).
  prep  --dataset DS : low-pass each aligned unfiltered map (v2_scoring/aligned/full/) to the common
                       resolution -> v2_scoring/common/<name>.mrc, and write common/per_dataset/common_DS.csv
                       (the input format of score_phenix_cc.py; cutoff_A = common resolution)
  stats              : mean +- SD (n=3) per dataset x picker -> v2_scoring/v2_phenix_cc_common_stats.csv
"""
import argparse
import csv
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_map_correlations as fit  # noqa: E402

S = fit.ROOT / "v2_scoring"
C = S / "common"
JOBS = S / "v2_job_reference.csv"


def prep(ds):
    rows = list(csv.DictReader((S / "aligned" / "per_dataset" / f"aligned_{ds}.csv").open()))
    common = max(float(r["gsfsc"]) for r in rows)
    out = []
    for r in rows:
        name = f"{ds}_{r['picker']}_J{r['job']}"
        dst = C / f"{name}.mrc"
        if not dst.exists():
            vol = fit.load_volume(S / "aligned" / "full" / f"{name}.mrc")
            fit.write_volume(dst, fit.lowpass_volume(vol, common).data, vol)
        out.append({"dataset": ds, "picker": r["picker"], "job": r["job"], "hand": r["hand"],
                    "cutoff_A": f"{common:.4f}", "gsfsc": r["gsfsc"]})
        print(f"{name}: GS-FSC {float(r['gsfsc']):.2f} -> common {common:.2f} A", flush=True)
    p = C / "per_dataset" / f"common_{ds}.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"wrote {p}")


def stats():
    jobs = {(r["dataset"], r["picker"]): r for r in csv.DictReader(JOBS.open())}
    per, res = [], []
    for ds in dict.fromkeys(r["dataset"] for r in jobs.values()):
        f = S / "phenix_common" / f"phenix_cc_common_{ds}.csv"
        for r in csv.DictReader(f.open()):
            j = jobs[(ds, r["picker"])]
            per.append({"dataset": ds, "picker": j["picker_name"], "replicate": j["replicate"], "job": r["job"],
                        "gsfsc_A": j["gsfsc_A"], "common_res_A": r["cutoff_A"], "hand": r["hand"],
                        **{k: r[k] for k in r if k.startswith("phenix_cc")}})
    keys = [k for k in per[0] if k.startswith("phenix_cc")]
    for ds in dict.fromkeys(p["dataset"] for p in per):
        for pk in dict.fromkeys(p["picker"] for p in per):
            g = [p for p in per if p["dataset"] == ds and p["picker"] == pk]
            s = {"dataset": ds, "picker": pk, "common_res_A": g[0]["common_res_A"], "n": len(g)}
            for k in keys:
                v = [float(p[k]) for p in g]
                s[f"{k}_mean"], s[f"{k}_sd"] = f"{st.mean(v):.4f}", f"{st.stdev(v):.4f}"
            res.append(s)
    for path, rows in ((S / "v2_phenix_cc_common_per_map.csv", per), (S / "v2_phenix_cc_common_stats.csv", res)):
        with path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {path} ({len(rows)} rows)")


ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["prep", "stats"])
ap.add_argument("--dataset")
a = ap.parse_args()
C.mkdir(parents=True, exist_ok=True)
prep(a.dataset) if a.mode == "prep" else stats()
