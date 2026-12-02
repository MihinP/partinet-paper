#!/usr/bin/env python3
"""Supplementary figure: CryoSPARC gold-standard FSC (corrected) for every CryoPPP v2 map.

7 rows (datasets) x 5 columns (pickers); each panel overlays the 3 replicates (user-marked class per replicate,
v2_scoring/v2_job_reference.csv). Curves from v2_scoring/fsc_curves/<ds>_<picker>_<rep>_J<job>.csv (curve
gsfsc_corrected). x axis per row: 0 to 1.5x the best GS-FSC frequency. Dashed line: FSC = 0.143. Legend: replicate, job, GS-FSC. Writes figures/supp_fsc_v2_replicates.{pdf,png}.
Usage: .venv/bin/python -I scripts/plot_fsc_v2_replicates.py [--curve gsfsc_corrected|gsfsc_tightmask|...] [--out <stem>]
Map-model montage: --curve map_vs_model_masked --out figures/supp_mapmodel_fsc_v2_replicates (legend = mtriage
FSC 0.143 crossing; maps were rigid-fitted to the EMDB map and low-passed to their GS-FSC before mtriage).
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "v2_scoring"
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet_v2", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
REP_COLORS = {"r1": "#2a78d6", "r2": "#eb6834", "r3": "#1baf7a"}   # validated categorical slots 1-3
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
RES_TICKS = [40, 20, 15, 10, 8, 7, 6, 5, 4, 3.5, 3, 2.5, 2]
XPAD = 1.5   # x axis to 1.5x the best GS-FSC frequency of the row (or Nyquist if lower)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--curve", default="gsfsc_corrected")
    ap.add_argument("--out", default=str(ROOT / "figures" / "supp_fsc_v2_replicates"))
    a = ap.parse_args()
    jobs = list(csv.DictReader((S / "v2_job_reference.csv").open()))
    model = a.curve.startswith("map_vs_model")
    # legend value: GS-FSC for half-map curves, map-model FSC 0.143 crossing (mtriage) for model curves
    mm = {(r["dataset"], r["job"]): float(r["d_fsc_model_0143"])
          for r in csv.DictReader((S / "v2_phenix_cc_per_map.csv").open())}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.5, "axes.linewidth": 0.6,
                         "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2,
                         "ytick.major.size": 2, "axes.edgecolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    fig, axes = plt.subplots(len(DATASETS), len(PICKERS), figsize=(7.2, 10.2), sharey=True)
    for i, ds in enumerate(DATASETS):
        fmax, best = 0.0, min(float(r["gsfsc_A"]) for r in jobs if r["dataset"] == ds)
        for j, (pk, pname) in enumerate(PICKERS):
            ax = axes[i, j]
            for jr in sorted((r for r in jobs if r["dataset"] == ds and r["picker_name"] == pk),
                             key=lambda r: r["replicate"]):
                f = S / "fsc_curves" / f"{ds}_{jr['picker']}_J{jr['job']}.csv"
                pts = [(float(r["freq_invA"]), float(r["fsc"])) for r in csv.DictReader(f.open())
                       if r["curve"] == a.curve]
                x, y = np.array(pts).T
                fmax = max(fmax, x.max())
                ax.plot(x, y, color=REP_COLORS[jr["replicate"]], lw=1.0,
                        label=f"{jr['replicate']} J{jr['job']}  "
                              f"{(mm[(ds, jr['job'])] if model else float(jr['gsfsc_A'])):.1f} Å")
            ax.axhline(0.143, color=INK2, lw=0.6, ls=(0, (3, 2)))
            ax.axhline(0, color=GRID, lw=0.5)
            ax.set_ylim(-0.05, 1.02)
            ax.set_yticks([0, 0.143, 0.5, 1.0]); ax.set_yticklabels(["0", "0.143", "0.5", "1"])
            ax.grid(axis="y", color=GRID, lw=0.4)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
            leg = ax.legend(loc="upper right", fontsize=4.8, frameon=False, handlelength=1.2,
                            handletextpad=0.4, borderaxespad=0.2, labelspacing=0.25)
            for t in leg.get_texts():
                t.set_color(INK)
            if i == 0:
                ax.set_title(pname, fontsize=7.5, color=INK, fontweight="bold", pad=4)
            if j == 0:
                ax.set_ylabel(f"EMPIAR-{ds}\n{'Map-model FSC' if model else 'FSC'}", fontsize=6.8, color=INK)
        xmax = min(fmax, XPAD / best)
        ticks = []
        for r in RES_TICKS:   # keep labels at least 13% of the axis apart
            t = 1 / r
            if t <= xmax * 1.001 and (not ticks or t - ticks[-1] >= 0.13 * xmax):
                ticks.append(t)
        for ax in axes[i]:
            ax.set_xlim(0, xmax)
            ax.set_xticks(ticks)
            ax.set_xticklabels([f"{1/t:g}" for t in ticks])
    for ax in axes[-1]:
        ax.set_xlabel("Resolution (Å)", fontsize=6.8, color=INK)
    fig.tight_layout(h_pad=0.8, w_pad=0.4)
    for ext in ("pdf", "png"):
        fig.savefig(f"{a.out}.{ext}", dpi=300)
    print(f"wrote {a.out}.pdf/.png")


if __name__ == "__main__":
    main()
