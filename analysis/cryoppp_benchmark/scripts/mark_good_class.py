#!/usr/bin/env python3
"""Set good_job in v2_scoring/good_class_marking.csv. Usage: mark_good_class.py DS PICKER REP JOB|none [note]"""
import csv, sys
from pathlib import Path
p = Path(__file__).resolve().parent.parent / "v2_scoring" / "good_class_marking.csv"
rows = list(csv.DictReader(p.open())); ds, pk, rep, job = sys.argv[1:5]
hit = [r for r in rows if (r["dataset"], r["picker"], r["replicate"]) == (ds, pk, rep)]
assert len(hit) == 1, (ds, pk, rep)
r = hit[0]
assert job == "none" or job in (r["class0_job"], r["class1_job"]), job
r["good_job"] = job
if len(sys.argv) > 5: r["note"] = sys.argv[5]
w = csv.DictWriter(p.open("w", newline=""), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(ds, pk, rep, "->", job, "(changed)" if job != r["auto_best_job"] else "(auto)")
