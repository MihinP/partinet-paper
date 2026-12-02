#!/usr/bin/env python3
"""exp8 in the style of fig6a_precision_recall: PartiNet precision vs recall as the router (dy) threshold is
swept (conf fixed at 0.1), over iso-F1 curves. Reads results/exp8_dy_scores.csv; writes
results/figures/fig_dy_sweep_precision_recall.{pdf,svg}.

    python3 scripts/plot_exp8_dy_pr.py [--size W H]
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import plot_exp6_pr  # noqa: E402
from plot_pick_scores import INK, MUTED  # noqa: E402
from plot_pr_panels import FIG5A_TEXT_SCALE, scale_text  # noqa: E402
from plot_timings import save, style  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GREEN = plot_exp6_pr.GREEN
P_MAX = plot_exp6_pr.P_MAX


def load(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        rows = [{"dy": float(r["dy"]), "p": float(r["precision"]), "r": float(r["recall"]),
                 "f1": float(r["f1"]), "n": int(r["n_particles"]), "hard": int(r["n_hard"]),
                 "hard_pct": float(r["hard_pct"]), "n_ref": int(r["n_ref"])}
                for r in csv.DictReader(f) if r["precision"]]
    return sorted(rows, key=lambda r: r["dy"])


def _points(ax: plt.Axes, rows: list[dict], scale: float = 1.0) -> dict:
    ax.plot([r["r"] for r in rows], [r["p"] for r in rows], color=GREEN, lw=1.2, alpha=0.5, zorder=1)
    best = max(rows, key=lambda r: r["f1"])
    for r in rows:
        default = abs(r["dy"] - 0.5) < 1e-6
        ax.scatter(r["r"], r["p"], s=(42 if default else 16) * scale, facecolor=GREEN if default else "white",
                   edgecolor=GREEN, linewidth=1.0 if default else 1.2, zorder=3)
    ax.scatter(best["r"], best["p"], s=130 * scale, facecolor="none", edgecolor=INK, linewidth=0.9, zorder=2)
    return best


def plot_pr(ax: plt.Axes, rows: list[dict]) -> None:
    plot_exp6_pr.draw_iso_f1(ax)
    best = _points(ax, rows)
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, P_MAX)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.scatter([], [], s=42, color=GREEN, label="dy = 0.5 (default)")
    ax.scatter([], [], s=16, facecolor="white", edgecolor=GREEN, linewidth=1.2, label="Other dy")
    ax.legend(loc="lower left", frameon=False, handletextpad=0.2)

    # zoomed inset: every dy labelled "dy (hard %)"
    rs, ps = [r["r"] for r in rows], [r["p"] for r in rows]
    x0, x1 = min(rs) - 0.003, max(rs) + 0.003
    y0, y1 = min(ps) - 0.004, max(ps) + 0.004
    ins = ax.inset_axes([0.36, 0.10, 0.60, 0.46])
    _points(ins, rows, scale=1.0)
    for i, r in enumerate(rows):
        left = i % 2 == 1
        text = f"{r['dy']:.1f} ({r['hard_pct']:.0f}%)"
        if r is best:
            text = f"{text}  F1 {r['f1']:.3f}" if not left else f"F1 {r['f1']:.3f}  {text}"
        ins.annotate(text, (r["r"], r["p"]), xytext=((-1 if left else 1) * (11 if r is best else 7), 0), textcoords="offset points",
                     ha="right" if left else "left", va="center", fontsize=5.2, color=INK,
                     fontweight="bold" if r is best else "normal")
    ins.set_xlim(x0, x1)
    ins.set_ylim(y0, y1)
    ins.tick_params(labelsize=5.0, length=2)
    ins.set_facecolor("white")
    for sp in ins.spines.values():
        sp.set_visible(True)
        sp.set_linewidth(0.6)
        sp.set_color(MUTED)
    ins.set_title("Zoom — label: dy (% micrographs on hard path)", fontsize=5.5, loc="left", pad=3, color=INK)
    ax.indicate_inset_zoom(ins, edgecolor=MUTED, lw=0.6, alpha=0.8)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=str(ROOT / "results" / "exp8_dy_scores.csv"))
    parser.add_argument("--outdir", default=str(ROOT / "results" / "figures"))
    parser.add_argument("--size", nargs=2, type=float, default=(7.0, 5.6))
    args = parser.parse_args()
    rows = load(Path(args.csv))
    for r in rows:
        print(f"dy={r['dy']:.1f} hard={r['hard']} ({r['hard_pct']:.1f}%) n={r['n']} "
              f"P={r['p']:.3f} R={r['r']:.3f} F1={r['f1']:.3f}")
    outdir = Path(args.outdir)
    style()
    fig, ax = plt.subplots(figsize=tuple(args.size))
    plot_pr(ax, rows)  # no title or footnote (user 2026-11-27); details are in README exp8
    scale_text(fig, FIG5A_TEXT_SCALE)
    save(fig, outdir, "fig_dy_sweep_precision_recall")


if __name__ == "__main__":
    main()
