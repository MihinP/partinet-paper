#!/usr/bin/env python3
"""Summarise the <ds>_v2 replicate trees (scripts/build_10017_v2.py, scripts/build_dataset_v2.py).

Per dataset x picker x replicate: picks (summed over sources), duplicates rejected, extracted,
each hetero class's particle count and refine GS-FSC, best class (lower GS-FSC), random seeds.
Writes <ds>_v2_summary.csv and <ds>_v2_stats.csv per dataset, and v2_stats_all.csv
(every dataset with a manifest, including 10017). Incomplete jobs are left blank.
Usage: .venv/bin/python -I scripts/summarize_v2.py [ds|all]
"""
from __future__ import annotations

import csv
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
ALL = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]


def job(uid: str) -> dict:
    return json.loads((PROJ / uid / "job.json").read_text())


def done(uid: str) -> bool:
    try:
        return job(uid)["status"] == "completed"
    except FileNotFoundError:
        return False


def count(uid: str, group: str):
    if not done(uid):
        return None
    for g in job(uid)["output_result_groups"]:
        if g["name"] == group:
            n = g["num_items"]
            return int(n[-1] if isinstance(n, list) else n)
    return None


def total(uids: list[str], group: str):
    ns = [count(u, group) for u in uids]
    return None if any(n is None for n in ns) else sum(ns)


def gsfsc(uid: str):
    if not done(uid):
        return None
    for g in job(uid)["output_result_groups"]:
        if g["name"] == "volume":
            return float(g["latest_summary_stats"]["fsc_info_best"]["radwn_final_A"])
    return None


def seed(uid: str):
    try:
        return job(uid).get("params_base", {}).get("random_seed", {}).get("value")
    except FileNotFoundError:
        return None


def as_list(x):
    return x if isinstance(x, list) else [x]


def summarise(ds: str) -> list[dict]:
    m = json.loads((ROOT / f"{ds}_v2_manifest.json").read_text())
    rows = []
    for picker, p in m["pickers"].items():
        src_group = "particles" if p["source_type"] == "topaz_extract" else "imported_particles"
        base = {"dataset": ds, "picker": picker, "picks": total(as_list(p["source"]), src_group),
                "duplicates_rejected": count(p["rmdup"], "particles_rejected"),
                "extracted": total(as_list(p["extract"]), "particles")}
        for r, rep in p["replicates"].items():
            row = {**base, "replicate": r, "abinit": rep["abinit"], "hetero": rep["hetero"]}
            classes = []
            for k in (0, 1):
                n, g = count(rep["hetero"], f"particles_class_{k}"), gsfsc(rep[f"refine_class{k}"])
                row[f"class{k}_particles"], row[f"class{k}_gsfsc_A"] = n, g
                row[f"refine_class{k}"] = rep[f"refine_class{k}"]
                if g is not None:
                    classes.append((g, n, k))
            if len(classes) == 2:
                g, n, k = min(classes)
                row.update(best_class=k, best_gsfsc_A=round(g, 3), best_particles=n)
            row.update(seed_abinit=seed(rep["abinit"]), seed_hetero=seed(rep["hetero"]),
                       seed_refine0=seed(rep["refine_class0"]), seed_refine1=seed(rep["refine_class1"]))
            rows.append(row)
    fields = ["dataset", "picker", "replicate", "picks", "duplicates_rejected", "extracted", "abinit", "hetero",
              "refine_class0", "class0_particles", "class0_gsfsc_A", "refine_class1", "class1_particles",
              "class1_gsfsc_A", "best_class", "best_gsfsc_A", "best_particles",
              "seed_abinit", "seed_hetero", "seed_refine0", "seed_refine1"]
    with open(ROOT / f"{ds}_v2_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    stats = []
    for picker in m["pickers"]:
        rs = [r for r in rows if r["picker"] == picker and r.get("best_gsfsc_A") is not None]
        g = [r["best_gsfsc_A"] for r in rs]
        n = [r["best_particles"] for r in rs]
        stats.append({"dataset": ds, "picker": picker, "n_replicates": len(rs),
                      "gsfsc_mean_A": round(st.mean(g), 3) if g else None,
                      "gsfsc_sd_A": round(st.stdev(g), 3) if len(g) > 1 else None,
                      "particles_mean": round(st.mean(n)) if n else None,
                      "particles_sd": round(st.stdev(n)) if len(n) > 1 else None})
    with open(ROOT / f"{ds}_v2_stats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stats[0]))
        w.writeheader()
        w.writerows(stats)
    print(f"{ds}: {sum(r.get('best_gsfsc_A') is not None for r in rows)}/{len(rows)} replicate trees complete")
    return stats


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    dss = [d for d in ALL if (ROOT / f"{d}_v2_manifest.json").exists()] if which == "all" else [which]
    stats = [s for ds in dss for s in summarise(ds)]
    if which == "all":
        with open(ROOT / "v2_stats_all.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(stats[0]))
            w.writeheader()
            w.writerows(stats)
        print(f"wrote {ROOT / 'v2_stats_all.csv'}")
    for s in stats:
        print(s)


if __name__ == "__main__":
    main()
