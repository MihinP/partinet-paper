#!/usr/bin/env python3
"""Montage of masked map-to-model FSC curves for the 35 picker reconstructions."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter
import numpy as np

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
OUT = ROOT / "figures" / "map_model_fsc_montage.png"
N_SHELLS = 120

PICKERS = [
    ("cryolo", "crYOLO"),
    ("topaz", "Topaz"),
    ("partinet", "PartiNet"),
    ("cryosegnet", "CryoSegNet"),
    ("cryotransformer", "CryoTransformer"),
]
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]


def load_curve(path: Path) -> tuple[np.ndarray, np.ndarray]:
    data = np.loadtxt(path)
    freq = data[:, 0]
    fsc = data[:, 1]
    keep = np.isfinite(freq) & np.isfinite(fsc) & (freq > 0)
    order = np.argsort(freq[keep])
    return freq[keep][order], fsc[keep][order]


def shell_average(freq: np.ndarray, fsc: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    edges = np.linspace(freq.min(), freq.max(), N_SHELLS + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    mean = np.empty(N_SHELLS)
    for i in range(N_SHELLS):
        sel = (freq >= edges[i]) & (freq < edges[i + 1])
        mean[i] = np.mean(fsc[sel]) if np.any(sel) else np.nan
    keep = np.isfinite(mean)
    return centers[keep], mean[keep]


def jobs() -> dict[tuple[str, str], str]:
    rows = csv.DictReader((ROOT / "existing_job_reference.csv").open())
    return {(row["dataset"], row["picker"]): row["job"] for row in rows}


def crossings() -> dict[tuple[str, str], tuple[str, str]]:
    rows = csv.DictReader((ROOT / "map_model_fsc.csv").open())
    return {
        (row["dataset"], row["picker"]): (row["map_model_fsc_05"], row["map_model_fsc_0143"])
        for row in rows
    }


def main() -> None:
    index = jobs()
    values = crossings()
    fig, axes = plt.subplots(
        len(DATASETS),
        len(PICKERS),
        figsize=(30, 34),
        sharex=True,
        sharey=True,
        constrained_layout=True,
    )
    for i, dataset in enumerate(DATASETS):
        for j, (picker, label) in enumerate(PICKERS):
            ax = axes[i, j]
            job = index[(dataset, picker)]
            path = ROOT / "fsc" / f"{dataset}_{picker}_J{job}" / "fsc_model.masked.mtriage.log"
            freq, fsc = shell_average(*load_curve(path))
            ax.plot(1.0 / freq, fsc, color="#1f4e79", lw=2.4)
            ax.axhline(0.5, color="#c23b22", lw=1.8, ls="--")
            ax.axhline(0.143, color="#7b2d8e", lw=1.8, ls="--")
            ax.set_xscale("log")
            ax.set_xlim(80, 3)
            ax.set_ylim(-0.15, 1.05)
            ax.xaxis.set_major_locator(FixedLocator([60, 30, 15, 8, 4]))
            ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _pos: f"{value:.0f}"))
            ax.xaxis.set_minor_locator(FixedLocator([]))
            ax.tick_params(axis="y", labelsize=15)
            ax.tick_params(axis="x", which="major", labelsize=16, labelrotation=90, pad=2)
            for tick in ax.get_xticklabels() + ax.get_yticklabels():
                tick.set_fontweight("bold")
            at_05, at_0143 = values[(dataset, picker)]
            ax.text(
                0.97,
                0.97,
                f"FSC@0.5: {float(at_05):.2f} Å\nFSC@0.143: {float(at_0143):.2f} Å",
                transform=ax.transAxes,
                ha="right",
                va="top",
                fontsize=13,
                fontweight="bold",
                linespacing=1.35,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 2},
            )
            if i == 0:
                ax.set_title(label, fontsize=20, fontweight="bold")
            if j == 0:
                ax.set_ylabel(f"EMPIAR-{dataset}\nFSC", fontsize=16, fontweight="bold")
            if i == len(DATASETS) - 1:
                ax.set_xlabel("Resolution (Å)", fontsize=18, fontweight="bold")
    fig.suptitle("Map-to-model FSC", fontsize=26, fontweight="bold")
    fig.canvas.draw()
    for ax in axes[-1, :]:
        for tick in ax.get_xticklabels():
            tick.set_fontweight("bold")
    for ax in axes[:, 0]:
        for tick in ax.get_yticklabels():
            tick.set_fontweight("bold")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=160)
    pdf = OUT.with_suffix(".pdf")
    fig.savefig(pdf)
    print(OUT)
    print(pdf)


if __name__ == "__main__":
    main()
