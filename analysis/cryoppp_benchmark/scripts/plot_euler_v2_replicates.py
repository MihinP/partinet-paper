#!/usr/bin/env python3
"""Supplementary figure: viewing-direction (Euler) distributions for the CryoPPP v2 maps.

7 rows (datasets) x 5 columns (pickers). Per cell, the replicate with the median GS-FSC of its three (user-marked
classes, v2_scoring/v2_job_reference.csv). Poses from the homogeneous refinement particles.cs
(alignments3D/pose, CryoSPARC rotation vector), each map in its OWN frame (not comparable in position between cells;
the spread/concentration is what compares).

Viewing direction = third row of R = expmap(pose) (same convention as pyem/RELION: tilt = arccos(R[2,2]),
rot = atan2(R[2,1], R[2,0])). Plotted as azimuth (rot) vs elevation (90 - tilt) on 5 x 5 degree bins; colour =
particles per bin relative to a uniform distribution over the sphere (1 = uniform), log scale shared by all panels.
Writes figures/supp_euler_v2_replicates.{pdf,png} and v2_scoring/euler_median_replicates.csv.
Run in Slurm: .venv/bin/python -I scripts/plot_euler_v2_replicates.py
"""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "v2_scoring"
PROJECT = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet_v2", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
INK, INK2 = "#0b0b0b", "#52514e"
# single-hue sequential ramp (validated blue ramp, light -> dark)
CMAP = LinearSegmentedColormap.from_list("blue_seq", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#256abf",
                                                      "#184f95", "#0d366b"])
STEP = 5.0
VMIN, VMAX = 0.1, 20.0


def particles_file(job: str) -> Path:
    d = json.loads((PROJECT / f"J{job}" / "job.json").read_text())
    for r in d["output_results"]:
        if r["group_name"] == "particles" and r["name"] == "alignments3D":
            return PROJECT / r["metafiles"][-1]
    raise RuntimeError(f"J{job}: no alignments3D output")


def view_angles(pose: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    R = Rotation.from_rotvec(pose).as_matrix()
    v = R[:, 2, :]                                   # third row
    tilt = np.degrees(np.arccos(np.clip(v[:, 2], -1, 1)))
    rot = np.degrees(np.arctan2(v[:, 1], v[:, 0]))
    return rot, 90.0 - tilt


def density(az, el):
    ab = np.arange(-180, 180 + STEP, STEP)
    eb = np.arange(-90, 90 + STEP, STEP)
    h, _, _ = np.histogram2d(az, el, bins=[ab, eb])
    # expected fraction per bin for a uniform sphere: (d az / 360) * (sin e2 - sin e1) / 2
    frac = (STEP / 360.0) * (np.sin(np.radians(eb[1:])) - np.sin(np.radians(eb[:-1]))) / 2.0
    rel = h / (len(az) * frac[None, :])
    return ab, eb, rel


def main():
    jobs = list(csv.DictReader((S / "v2_job_reference.csv").open()))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.0, "axes.linewidth": 0.5,
                         "xtick.major.width": 0.4, "ytick.major.width": 0.4, "xtick.major.size": 1.8,
                         "ytick.major.size": 1.8, "axes.edgecolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    fig, axes = plt.subplots(len(DATASETS), len(PICKERS), figsize=(7.2, 7.6), sharex=True, sharey=True)
    norm = LogNorm(VMIN, VMAX)
    rows = []
    for i, ds in enumerate(DATASETS):
        for j, (pk, pname) in enumerate(PICKERS):
            reps = sorted((r for r in jobs if r["dataset"] == ds and r["picker_name"] == pk),
                          key=lambda r: float(r["gsfsc_A"]))
            med = reps[1]                               # median GS-FSC of the three
            cs = np.load(particles_file(med["job"]))
            az, el = view_angles(cs["alignments3D/pose"].astype(np.float64))
            ab, eb, rel = density(az, el)
            ax = axes[i, j]
            ax.pcolormesh(ab, eb, np.clip(rel, VMIN, VMAX).T, cmap=CMAP, norm=norm, rasterized=True)
            ax.set_xlim(-180, 180); ax.set_ylim(-90, 90)
            ax.set_xticks([-180, 0, 180]); ax.set_yticks([-90, 0, 90])
            ax.text(0.02, 0.97, f"{med['replicate']} J{med['job']}  {float(med['gsfsc_A']):.1f} Å\n"
                                f"n = {len(az):,}", transform=ax.transAxes, va="top", ha="left", fontsize=4.8,
                    color=INK, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
            if i == 0:
                ax.set_title(pname, fontsize=7.5, color=INK, fontweight="bold", pad=4)
            if j == 0:
                ax.set_ylabel(f"EMPIAR-{ds}\nElevation (°)", fontsize=6.3, color=INK)
            if i == len(DATASETS) - 1:
                ax.set_xlabel("Azimuth (°)", fontsize=6.3, color=INK)
            occupied = rel > 0
            rows.append({"dataset": ds, "picker": pk, "replicate": med["replicate"], "job": med["job"],
                         "gsfsc_A": med["gsfsc_A"], "gsfsc_all3": ";".join(f"{float(r['gsfsc_A']):.2f}" for r in reps),
                         "n_particles": len(az), "max_rel_density": round(float(rel.max()), 2),
                         "frac_bins_occupied": round(float(occupied.mean()), 3)})
            print(rows[-1], flush=True)
    fig.tight_layout(rect=(0, 0.075, 1, 1), h_pad=0.6, w_pad=0.5)
    cax = fig.add_axes([0.30, 0.042, 0.40, 0.011])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=CMAP), cax=cax, orientation="horizontal")
    cb.set_ticks([0.1, 0.3, 1, 3, 10, 20]); cb.set_ticklabels(["≤0.1", "0.3", "1", "3", "10", "≥20"])
    cb.ax.tick_params(labelsize=5.5, colors=INK2)
    cb.set_label("Particles per view relative to a uniform distribution", fontsize=6.0, color=INK)
    out = ROOT / "figures" / "supp_euler_v2_replicates"
    for ext in ("pdf", "png"):
        fig.savefig(f"{out}.{ext}", dpi=300)
    with (S / "euler_median_replicates.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"wrote {out}.pdf/.png")


if __name__ == "__main__":
    main()
