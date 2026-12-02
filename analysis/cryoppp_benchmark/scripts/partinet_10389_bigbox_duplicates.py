#!/usr/bin/env python3
"""Split PartiNet 10389 duplicate removals into big-box-over-small-box pairs vs the rest.

Each removed pick (2D classification particles_rejected, J350 + J356, 20 A; and
Remove Duplicates J847 particles_rejected, 80 A) is matched back to its PartiNet box
(_rlnDiameter in partinet_star_files/10389{A,B}.star, via micrograph + coordinates).
Its partner is the nearest pick that survived the same job, within that job's distance.
A pair is "big box over small box" when the larger box is >= RATIO x the smaller one.
Writes reslog-free summary to stdout and per-pick rows to
partinet_10389_bigbox_duplicates.csv. Run with .venv/bin/python -I.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
STARS = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/partinet_star_files")
RATIO = 1.5
SIGN = int(__import__("os").environ.get("SHIFT_SIGN", "-1"))  # aligned centre = location + SIGN*shift; 0 = no shift
# (label, min distance A, kept .cs files, rejected .cs files)
STAGES = [
    ("2D classification", 20.0, ["J350/J350_020_particles.cs", "J356/J356_020_particles.cs"],
     ["J350/J350_particles_rejected.cs", "J356/J356_particles_rejected.cs"]),
    ("Remove Duplicates", 80.0, ["J847/particles_kept.cs"], ["J847/particles_rejected.cs"]),
]


def mic_name(path: bytes) -> str:
    return path.decode().split("/")[-1].split("_", 1)[1]  # strip CryoSPARC uid prefix


def diameters() -> dict:
    d = {}
    for f in ("10389A.star", "10389B.star"):
        for line in open(STARS / f):
            p = line.split()
            if len(p) == 4 and p[0].endswith(".mrc"):
                d[(p[0], round(float(p[1])), round(float(p[2])))] = float(p[3])
    return d


def load(files: list[str], diam: dict):
    a = np.concatenate([np.load(PROJ / f) for f in files])
    shape = a["location/micrograph_shape"]
    x = a["location/center_x_frac"] * shape[:, 1]
    y = a["location/center_y_frac"] * shape[:, 0]
    mics = [mic_name(m) for m in a["location/micrograph_path"]]
    dia = []  # matched on the picked (unshifted) coordinates
    for m, xx, yy in zip(mics, x, y):
        hit = next((diam[k] for dx in (0, -1, 1) for dy in (0, -1, 1)
                    if (k := (m, round(xx) + dx, round(yy) + dy)) in diam), np.nan)
        dia.append(hit)
    psize = float(a["location/micrograph_psize_A"][0])
    if SIGN and "alignments2D/shift" in a.dtype.names:  # duplicate checks use the aligned centre
        sh = a["alignments2D/shift"] * (a["alignments2D/psize_A"] / psize)[:, None]
        x, y = x + SIGN * sh[:, 0], y + SIGN * sh[:, 1]
    return a["uid"], np.array(mics), x, y, np.array(dia), psize


def main() -> None:
    diam = diameters()
    rows = []
    for label, dist_A, kept_f, rej_f in STAGES:
        ku, km, kx, ky, kd, ps = load(kept_f, diam)
        ru, rm, rx, ry, rd, _ = load(rej_f, diam)
        r_px = dist_A / ps
        trees = {m: (cKDTree(np.c_[kx[km == m], ky[km == m]]), np.flatnonzero(km == m)) for m in set(km)}
        big = other = unpaired = unmatched = 0
        for i in range(len(ru)):
            if rm[i] not in trees:
                unpaired += 1
                continue
            t, idx = trees[rm[i]]
            dd, j = t.query([rx[i], ry[i]])
            if dd > r_px + 1:
                unpaired += 1
                continue
            j = idx[j]
            a, b = rd[i], kd[j]
            if np.isnan(a) or np.isnan(b):
                unmatched += 1
                kind = "unmatched"
            elif max(a, b) >= RATIO * min(a, b):
                big += 1
                kind = "big_over_small"
            else:
                other += 1
                kind = "similar_size"
            rows.append({"stage": label, "rejected_uid": int(ru[i]), "micrograph": rm[i],
                         "rejected_diam_px": a, "kept_uid": int(ku[j]), "kept_diam_px": b,
                         "dist_A": round(float(dd) * ps, 1), "kind": kind,
                         "rejected_is_larger": bool(a > b)})
        print(f"{label} ({dist_A:.0f} A, psize {ps:.3f} A): removed {len(ru)} | big-over-small {big} | "
              f"similar size {other} | no kept partner in range {unpaired} | diameter not found {unmatched}")
    out = ROOT / "partinet_10389_bigbox_duplicates.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
