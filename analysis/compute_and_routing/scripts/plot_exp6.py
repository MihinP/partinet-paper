#!/usr/bin/env python3
"""exp6 figure: PartiNet precision / recall / F1 against the confidence threshold, plus picks per
reference particle. Reads results/exp6_conf_scores.csv and writes
results/figures/exp6_conf_sweep.{pdf,svg}.

    python3 scripts/plot_exp6.py [CSV]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_timings import save, style  # noqa: E402

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
CSV = ROOT / "results" / "exp6_conf_scores.csv"
CHAIN_THRESHOLDS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]  # thresholds with a CryoSPARC 2D chain
# Fixed order, Dark2 (validated: CVD dE >= 11.6 adjacent, light surface)
SERIES = [("precision", "Precision", "#1b9e77", "o"),
          ("recall", "Recall", "#d95f02", "s"),
          ("f1", "F1", "#7570b3", "D")]
INK = "#333333"
MUTED = "#8a8a8a"


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else CSV
    with path.open(newline="") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: float(r["conf"]))
    conf = [float(r["conf"]) for r in rows]
    val = {k: [float(r[k]) if r[k] else float("nan") for r in rows] for k, *_ in SERIES}
    per_ref = [int(r["n_particles"]) / int(r["n_ref"]) for r in rows]

    style()
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw={"width_ratios": [1.6, 1]})

    for key, label, color, marker in SERIES:
        ax.plot(conf, val[key], color=color, lw=1.5, label=label, zorder=2)
        chain = [(c, v) for c, v in zip(conf, val[key]) if any(abs(c - t) < 1e-6 for t in CHAIN_THRESHOLDS)]
        ax.plot([c for c, _ in chain], [v for _, v in chain], ls="none", marker=marker, ms=4,
                color=color, mec="white", mew=0.8, zorder=3)

    # direct end labels, nudged apart so near-equal end values do not collide
    ends = sorted(((val[k][-1], lab) for k, lab, *_ in SERIES), key=lambda e: e[0])
    placed: list[float] = []
    for y, lab in ends:
        y = max(y, placed[-1] + 0.06) if placed else y
        placed.append(y)
        ax.annotate(lab, (conf[-1], y), xytext=(5, 0), textcoords="offset points",
                    va="center", ha="left", color=INK, fontsize=7)

    i_best = max(range(len(rows)), key=lambda i: val["f1"][i] if val["f1"][i] == val["f1"][i] else -1)
    ax.axvline(conf[i_best], color=MUTED, lw=0.8, ls=(0, (3, 2)), zorder=1)
    ax.annotate(f"best F1 {val['f1'][i_best]:.3f}\nat conf > {conf[i_best]:.2f}",
                (conf[i_best], 0.02), xytext=(4, 0), textcoords="offset points",
                ha="left", va="bottom", color=INK, fontsize=7)
    ax.set_xlim(0, max(conf) + 0.12)
    ax.set_ylim(0, 1)
    ax.set_xlabel("PartiNet confidence threshold (keep conf > t)")
    ax.set_ylabel("Score vs reference picks")
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.legend(frameon=False, loc="upper center", ncol=3, bbox_to_anchor=(0.45, 1.13))

    ax2.plot(conf, per_ref, color=INK, lw=1.5)
    ax2.axhline(1, color=MUTED, lw=0.8, ls=(0, (3, 2)))
    ax2.set_yscale("log")
    ax2.set_xlim(0, max(conf))
    ax2.set_xlabel("Confidence threshold")
    ax2.set_ylabel("Picks per reference particle")
    ax2.grid(axis="y", which="major", color="#e6e6e6", lw=0.6)

    ax.set_title("Markers: thresholds sent to CryoSPARC 2D", loc="left", color=MUTED, fontsize=6, pad=16)
    out = ROOT / "results" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    save(fig, out, "exp6_conf_sweep")


if __name__ == "__main__":
    main()
