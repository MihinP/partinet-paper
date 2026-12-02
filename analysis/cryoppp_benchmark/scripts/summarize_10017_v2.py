#!/usr/bin/env python3
"""Summarise the 10017_v2 replicate trees (10017_v2_manifest.json, scripts/build_10017_v2.py).

Per picker x replicate: picks, duplicates rejected (45 A), extracted particles, each hetero
class's particle count and refine GS-FSC, the best class (lower GS-FSC), and random seeds.
Writes 10017_v2_summary.csv (one row per picker x replicate) and 10017_v2_stats.csv
(per picker mean +- SD over completed replicates). Jobs not completed are left blank.
Run with .venv/bin/python -I.
"""
from __future__ import annotations

import csv
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
MANIFEST = ROOT / "10017_v2_manifest.json"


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


def main() -> None:
    m = json.loads(MANIFEST.read_text())
    rows = []
    for picker, p in m["pickers"].items():
        src_group = "particles" if p["source_type"] == "topaz_extract" else "imported_particles"
        base = {"picker": picker, "picks": count(p["source"], src_group),
                "duplicates_rejected": count(p["rmdup"], "particles_rejected"),
                "extracted": count(p["extract"], "particles")}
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
    fields = ["picker", "replicate", "picks", "duplicates_rejected", "extracted", "abinit", "hetero",
              "refine_class0", "class0_particles", "class0_gsfsc_A", "refine_class1", "class1_particles",
              "class1_gsfsc_A", "best_class", "best_gsfsc_A", "best_particles",
              "seed_abinit", "seed_hetero", "seed_refine0", "seed_refine1"]
    with open(ROOT / "10017_v2_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    stats = []
    for picker in m["pickers"]:
        rs = [r for r in rows if r["picker"] == picker and r.get("best_gsfsc_A") is not None]
        g = [r["best_gsfsc_A"] for r in rs]
        n = [r["best_particles"] for r in rs]
        stats.append({"picker": picker, "n_replicates": len(rs),
                      "gsfsc_mean_A": round(st.mean(g), 3) if g else None,
                      "gsfsc_sd_A": round(st.stdev(g), 3) if len(g) > 1 else None,
                      "particles_mean": round(st.mean(n)) if n else None,
                      "particles_sd": round(st.stdev(n)) if len(n) > 1 else None})
    with open(ROOT / "10017_v2_stats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stats[0]))
        w.writeheader()
        w.writerows(stats)
    for s in stats:
        print(s)
    print(f"{sum(r.get('best_gsfsc_A') is not None for r in rows)}/{len(rows)} replicate trees complete")


if __name__ == "__main__":
    main()
