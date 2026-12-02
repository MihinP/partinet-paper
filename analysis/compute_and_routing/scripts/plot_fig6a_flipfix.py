#!/usr/bin/env python3
"""fig6a (exp6 PartiNet confidence sweep, precision vs recall) redrawn from the y-flip-corrected scores
(results/exp6_conf_scores_r250_flipfix.csv). Same drawing as plot_pr_panels.fig6a; writes a NEW figure
results/figures/fig6a_precision_recall_flipfix.{pdf,svg} and leaves fig6a_precision_recall untouched.

    python3 scripts/plot_fig6a_flipfix.py [--size W H]     # needs matplotlib (PartiNet env)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import plot_exp6_pr  # noqa: E402
from plot_pr_panels import FIG5A_TEXT_SCALE, footnote, scale_text  # noqa: E402
from plot_timings import save, style  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "exp6_conf_scores_r250_flipfix.csv"
P_MAX = 0.7  # corrected precision peaks at 0.64 (conf > 0.35)
# threshold -> label offset (points), ha
LABELS = {
    0.00: ((-6, 10), "right"),
    0.05: ((9, 0), "left"),
    0.10: ((10, 0), "left"),
    0.15: ((9, 0), "left"),
    0.20: ((9, -2), "left"),
    0.30: ((9, -4), "left"),
    0.50: ((24, -34), "left"),
    0.70: ((30, -66), "left"),
    0.90: ((34, -24), "left"),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", default=str(ROOT / "results" / "figures"))
    parser.add_argument("--size", nargs=2, type=float, default=(7.0, 5.6))
    args = parser.parse_args()
    rows = plot_exp6_pr.load(SRC)
    best = max(rows, key=lambda r: r["f1"])
    print(f"best F1 {best['f1']:.3f} at conf > {best['t']:.2f} (P {best['p']:.3f}, R {best['r']:.3f})")
    style()
    fig, ax = plt.subplots(figsize=tuple(args.size))
    saved_labels, saved_pmax = dict(plot_exp6_pr.PR_LABELS), plot_exp6_pr.P_MAX
    plot_exp6_pr.PR_LABELS.clear()
    plot_exp6_pr.PR_LABELS.update(LABELS)
    plot_exp6_pr.P_MAX = P_MAX
    try:
        plot_exp6_pr.plot_pr(ax, rows)
    finally:
        plot_exp6_pr.PR_LABELS.clear()
        plot_exp6_pr.PR_LABELS.update(saved_labels)
        plot_exp6_pr.P_MAX = saved_pmax
    ax.set_title("PartiNet confidence threshold sweep — precision vs recall\n(EMPIAR-10676, PartiNet-denoised)",
                 loc="left", pad=16)
    footnote(fig, "One PartiNet detection at confidence 0, thresholded with partinet star (keeps conf > t) in "
                  "steps of 0.05. True positive: one-to-one match within 250 px of a reference particle, using "
                  "the corrected reference orientation (2026-11-16). Dashed: iso-F1. Filled: thresholds sent to "
                  "CryoSPARC 2D classification.", width=82)
    scale_text(fig, FIG5A_TEXT_SCALE)
    save(fig, Path(args.outdir), "fig6a_precision_recall_flipfix")


if __name__ == "__main__":
    main()
