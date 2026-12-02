#!/usr/bin/env python3
"""Supplementary figure: ResLog plots for every CryoPPP v2 map (user-marked good class per replicate).

7 rows (datasets) x 5 columns (pickers); each panel overlays the 3 replicates. Points: CryoSPARC ResLog GS-FSC
resolution (tight mask, 0.143) per particle subset, plotted as 1/d^2 against N on a log axis (N = particles in the
reconstruction = 2 x half-set size, as in collect_reslog.bfit). Lines: least-squares fit 1/d^2 = (2/B) ln N + c
(slope -> B-factor, Rosenthal & Henderson 2003; height -> alignment/classification accuracy, Stagg et al. 2014).
Dotted vertical line: N = 10,000 (the fixed-N resolution in the main table). y axis shared per row, labelled in Å.
Legend: replicate, B-factor (Å^2). Data: v2_scoring/reslog/<ds>_<picker>_<rep>_<J>/reslog_at_0143.tsv.
Writes figures/supp_reslog_v2_replicates.{pdf,png}. Run: .venv/bin/python -I scripts/plot_reslog_v2_replicates.py
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, NullLocator
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "v2_scoring"
R = S / "reslog"
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet_v2", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
REP_COLORS = {"r1": "#2a78d6", "r2": "#eb6834", "r3": "#1baf7a"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
RES_TICKS = [30, 20, 15, 12, 10, 9, 8, 7, 6, 5.5, 5, 4.5, 4, 3.5, 3]
MASK = "fsc_tightmask"
N_FIX = 1e4


def load(ds, pk, rep, job):
    t = R / f"{ds}_{pk}_{rep}_{job}" / "reslog_at_0143.tsv"
    rows = [r.split("\t") for r in t.read_text().strip().splitlines()]
    h = rows[0]
    a = np.array([[float(x) for x in r] for r in rows[1:] if len(r) == len(h)])
    return 2 * a[:, 0], a[:, h.index(MASK)]


def main():
    man = list(csv.DictReader((S / "v2_reslog_manifest.csv").open()))
    per = {r["reslog_job"]: r for r in csv.DictReader((R / "v2_reslog_per_map.csv").open())}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.5, "axes.linewidth": 0.6,
                         "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2,
                         "ytick.major.size": 2, "axes.edgecolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    fig, axes = plt.subplots(len(DATASETS), len(PICKERS), figsize=(7.2, 10.2), sharey="row")
    for i, ds in enumerate(DATASETS):
        ymin, ymax, xmin, xmax = np.inf, 0, np.inf, 0
        for j, (pk, pname) in enumerate(PICKERS):
            ax = axes[i, j]
            for m in sorted((r for r in man if r["dataset"] == ds and r["picker"] == pk), key=lambda r: r["replicate"]):
                n, d = load(ds, pk, m["replicate"], m["reslog_job"])
                y = 1 / d ** 2
                col = REP_COLORS[m["replicate"]]
                slope, c = np.polyfit(np.log(n), y, 1)
                xx = np.array([n.min(), n.max()])
                ax.plot(xx, slope * np.log(xx) + c, color=col, lw=0.9)
                ax.plot(n, y, "o", ms=1.8, color=col, mec="none",
                        label=f"{m['replicate']}  B {float(per[m['reslog_job']]['B_tightmask']):.0f} Å²")
                ymin, ymax = min(ymin, y.min()), max(ymax, y.max())
                xmin, xmax = min(xmin, n.min()), max(xmax, n.max())
            ax.set_xscale("log")
            ax.axvline(N_FIX, color=INK2, lw=0.5, ls=(0, (1, 1.5)))
            ax.grid(axis="y", color=GRID, lw=0.4)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
            leg = ax.legend(loc="lower right", fontsize=4.8, frameon=False, handlelength=0.8,
                            handletextpad=0.3, borderaxespad=0.2, labelspacing=0.25, markerscale=1.5)
            for t in leg.get_texts():
                t.set_color(INK)
            if i == 0:
                ax.set_title(pname, fontsize=7.5, color=INK, fontweight="bold", pad=4)
            if j == 0:
                ax.set_ylabel(f"EMPIAR-{ds}\nResolution (Å)", fontsize=6.8, color=INK)
        pad = 0.08 * (ymax - ymin)
        lo, hi = max(ymin - pad, 0), ymax + pad
        ticks = [1 / r ** 2 for r in RES_TICKS if lo <= 1 / r ** 2 <= hi]
        if len(ticks) > 4:   # thin to at most 4 labels
            ticks = ticks[:: int(np.ceil(len(ticks) / 4))]
        for ax in axes[i]:
            ax.set_ylim(lo, hi)
            ax.yaxis.set_major_locator(FixedLocator(ticks))
            ax.set_yticklabels([f"{1/np.sqrt(t):g}" for t in ticks])
            ax.set_xlim(xmin / 1.25, xmax * 1.25)
            ax.xaxis.set_major_locator(FixedLocator([v for v in (1e3, 3e3, 1e4, 3e4, 1e5) if xmin / 1.25 <= v <= xmax * 1.25]))
            ax.xaxis.set_minor_locator(NullLocator())
            ax.set_xticklabels([f"{v/1e3:g}k" for v in ax.get_xticks()])
    for ax in axes[-1]:
        ax.set_xlabel("Particles (log scale)", fontsize=6.8, color=INK)
    fig.tight_layout(h_pad=0.8, w_pad=0.4)
    out = ROOT / "figures" / "supp_reslog_v2_replicates"
    for ext in ("pdf", "png"):
        fig.savefig(f"{out}.{ext}", dpi=300)
    print(f"wrote {out}.pdf/.png")


if __name__ == "__main__":
    main()
