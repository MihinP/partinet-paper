#!/usr/bin/env python3
"""Score each exp8 STAR (exp8_dy_sweep/stars/partinet_dy_<dy>.star, conf > 0.1) against the EMPIAR-10676
reference (score_picks.py: one-to-one pairs within 250 px) and add the router easy/hard counts from each
detect log. Writes results/exp8_dy_scores.csv.

    python3 scripts/exp8_score_dy.py
"""
from __future__ import annotations

import csv
import importlib.util
import re
from pathlib import Path

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
EXP = ROOT / "exp8_dy_sweep"
CSV_OUT = ROOT / "results" / "exp8_dy_scores.csv"
NAME_RE = re.compile(r"partinet_dy_(\d+\.\d+)\.star$")
ROUTER_RE = re.compile(r"Router paths: easy=(\d+) hard=(\d+) \(dy_thres=([\d.]+)\)")
FIELDS = ["dy", "conf", "n_easy", "n_hard", "hard_pct", "n_particles", "tp", "fp", "fn", "n_ref",
          "n_pred_mics_scored", "precision", "recall", "f1", "detect_seconds"]


def router(dy: str) -> tuple[int, int, float | None]:
    d = EXP / "detect" / f"dy_{dy}"
    hits = [m for p in d.glob("*.log") for m in ROUTER_RE.finditer(p.read_text(errors="ignore"))]
    if not hits:
        raise SystemExit(f"no 'Router paths' line in {d}/*.log")
    easy, hard, thr = hits[-1].groups()
    assert abs(float(thr) - float(dy)) < 1e-6, (dy, thr)
    secs = None
    t = d / "timings.json"
    if t.is_file():
        import json
        secs = json.load(t.open())["wall_seconds"]
    return int(easy), int(hard), secs


def main() -> None:
    spec = importlib.util.spec_from_file_location("score_picks", ROOT / "scripts" / "score_picks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    reference = mod.load_reference(mod.REF_STAR)

    stars = sorted((m.group(1), p) for p in (EXP / "stars").glob("partinet_dy_*.star")
                   if (m := NAME_RE.search(p.name)))
    if not stars:
        raise SystemExit("no STAR files")
    rows = []
    for dy, path in stars:
        pred = mod.load_named_star(path)
        res = mod.score(reference, pred)
        if res["n_pred_mics_scored"] == 0 and pred:
            raise SystemExit(f"{path.name}: no micrograph names match the reference")
        easy, hard, secs = router(dy)
        res.update(dy=dy, conf="0.10", n_easy=easy, n_hard=hard, hard_pct=f"{100 * hard / (easy + hard):.1f}",
                   n_particles=sum(len(v) for v in pred.values()), detect_seconds=secs)
        for k in ("precision", "recall", "f1"):
            res[k] = mod.fmt(res[k])
        rows.append(res)
        print(f"dy={dy} easy={easy} hard={hard} n={res['n_particles']} P={res['precision']} "
              f"R={res['recall']} F1={res['f1']}")
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    with CSV_OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {CSV_OUT}")


if __name__ == "__main__":
    main()
