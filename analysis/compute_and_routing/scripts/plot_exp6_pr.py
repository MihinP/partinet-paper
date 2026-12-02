#!/usr/bin/env python3
"""exp6 figure in the style of fig5_pick_scores: (A) PartiNet precision vs recall as the confidence
threshold is swept, over iso-F1 curves; (B) picks per reference particle per threshold.
Reads results/exp6_conf_scores.csv; writes results/figures/exp6_conf_sweep_pr.{pdf,svg}.

    python3 scripts/plot_exp6_pr.py
"""
from __future__ import annotations

import argparse
import textwrap
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from plot_pick_scores import INK, MUTED  # noqa: E402
from plot_timings import COLORS, save, style  # noqa: E402

GREEN = COLORS["partinet"]
CHAIN = {0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7}  # thresholds sent to CryoSPARC 2D
P_MAX = 0.6
# threshold -> label offset (points), ha; thresholds not listed are unlabelled
PR_LABELS = {
    0.00: ((-6, 8), "right"),
    0.05: ((7, 0), "left"),
    0.10: ((9, 0), "left"),
    0.15: ((0, 9), "center"),
    0.20: ((0, 9), "center"),
    0.30: ((0, 9), "center"),
    0.50: ((14, -26), "left"),
    0.70: ((10, -42), "left"),
    0.90: ((4, 9), "left"),
}
BAR_THRESHOLDS = [0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]  # 0.9 = 4 picks


def load(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        rows = [
            {"t": float(r["conf"]), "p": float(r["precision"]), "r": float(r["recall"]),
             "f1": float(r["f1"]), "n": int(r["n_particles"]), "n_ref": int(r["n_ref"])}
            for r in csv.DictReader(f) if r["precision"]
        ]
    return sorted(rows, key=lambda r: r["t"])


def draw_iso_f1(ax: plt.Axes) -> None:
    for f in (0.2, 0.3, 0.4, 0.5):
        r = np.linspace(f / (2 - f) + 1e-4, 1.0, 300)
        p = f * r / (2 * r - f)
        keep = p <= P_MAX + 0.02
        ax.plot(r[keep], p[keep], color="#c8c8c8", lw=0.7, ls="--", zorder=0)
        r_top = f * P_MAX / (2 * P_MAX - f)  # where the curve meets the top of the axes
        ax.text(r_top, P_MAX + 0.005, f"{f:.1f}", fontsize=6.5, color=MUTED, va="bottom", ha="center")
    ax.text(0.03, P_MAX + 0.005, "F1", fontsize=6.5, color=MUTED, va="bottom", ha="center")


def plot_pr(ax: plt.Axes, rows: list[dict]) -> None:
    draw_iso_f1(ax)
    ax.plot([r["r"] for r in rows], [r["p"] for r in rows], color=GREEN, lw=1.2, alpha=0.5, zorder=1)
    best = max(rows, key=lambda r: r["f1"])
    for r in rows:
        chain = any(abs(r["t"] - c) < 1e-6 for c in CHAIN)
        ax.scatter(r["r"], r["p"], s=42 if chain else 16, facecolor=GREEN if chain else "white",
                   edgecolor=GREEN, linewidth=1.0 if chain else 1.2, zorder=3)
        lab = next((v for k, v in PR_LABELS.items() if abs(k - r["t"]) < 1e-6), None)
        if lab:
            (dx, dy), ha = lab
            text = f"t = {r['t']:.2f}"
            if r is best:
                text += f"  (best F1 {r['f1']:.3f})"
            ax.annotate(text, (r["r"], r["p"]), xytext=(dx, dy), textcoords="offset points", ha=ha,
                        va="center", fontsize=6.5, color=INK, zorder=4,
                        fontweight="bold" if r is best else "normal",
                        arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6, shrinkA=2, shrinkB=4)
                        if abs(dy) > 20 else None)
    ax.scatter(best["r"], best["p"], s=130, facecolor="none", edgecolor=INK, linewidth=0.9, zorder=2)

    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, P_MAX)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("A  Precision vs recall across thresholds", loc="left", pad=14)
    ax.scatter([], [], s=42, color=GREEN, label="Threshold with CryoSPARC 2D")
    ax.scatter([], [], s=16, facecolor="white", edgecolor=GREEN, linewidth=1.2, label="Scored only")
    ax.legend(loc="lower left", frameon=False, handletextpad=0.2)


def plot_ratio(ax: plt.Axes, rows: list[dict]) -> None:
    by_t = {round(r["t"], 2): r for r in rows}
    sel = [by_t[t] for t in BAR_THRESHOLDS if t in by_t]
    best = max(rows, key=lambda r: r["f1"])
    for i, r in enumerate(sel):
        ratio = r["n"] / r["n_ref"]
        chain = any(abs(r["t"] - c) < 1e-6 for c in CHAIN)
        ax.barh(i, ratio, height=0.62, color=GREEN if chain else "white", edgecolor=GREEN,
                linewidth=0 if chain else 1.2)
        ax.text(ratio * 1.12, i, f"{ratio:.2f}×" if ratio < 1 else f"{ratio:.1f}×",
                va="center", fontsize=6.5, color=INK)
    ax.axvline(1.0, color=INK, lw=0.8, ls=":")
    ax.text(1.0, len(sel) - 0.3, " 1× = reference count", fontsize=6.5, color=MUTED, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(3e-3, 100)
    ticks = [1e-2, 0.1, 1, 10, 100]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t:g}×" for t in ticks])
    ax.minorticks_off()
    ax.set_ylim(-0.6, len(sel) + 0.2)
    ax.set_yticks(range(len(sel)))
    ax.set_yticklabels([f"conf > {r['t']:.2f}" for r in sel], fontsize=7)
    for lab, r in zip(ax.get_yticklabels(), sel):
        if r is best:
            lab.set_fontweight("bold")
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Picks per reference particle")
    ax.set_title("B  Picks per reference particle", loc="left", pad=14)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=str(root / "results" / "exp6_conf_scores.csv"))
    parser.add_argument("--outdir", default=str(root / "results" / "figures"))
    args = parser.parse_args()
    rows = load(Path(args.csv))
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    style()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), gridspec_kw={"width_ratios": [1.35, 1], "wspace": 0.55})
    plot_pr(axes[0], rows)
    plot_ratio(axes[1], rows)
    n_ref = rows[0]["n_ref"]
    fig.suptitle(f"PartiNet confidence threshold sweep — EMPIAR-10676, PartiNet-denoised "
                 f"({n_ref:,} reference particles)", y=1.03)
    fig.text(
        0.0, -0.06,
        textwrap.fill("One PartiNet detection at confidence 0 (denoised_micrographs_v2.pt), thresholded with "
        "partinet star (keeps conf > t) in steps of 0.05. True positive: one-to-one match within 250 px of "
        "a reference particle. No detection exceeds conf 0.91. Filled: thresholds sent to CryoSPARC 2D "
        "classification. conf > 0.90 (4 picks) is omitted from B.", 135),
        fontsize=7, va="top",
    )
    save(fig, outdir, "exp6_conf_sweep_pr")


if __name__ == "__main__":
    main()
