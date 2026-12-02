#!/usr/bin/env python3
"""Supplementary UMAP figure: the prismPYP real-space UMAP of the 2,484 EMPIAR-10676 micrographs coloured by
every per-micrograph parameter available in router_umap_data.csv, plus clusters and both router scores.

Same layout as row A of fig_reviewer_computation (fig_umap_router.COMPACT). Line 1: Spearman rho with the
denoised-model router score. Line 2 ("rho | defocus"): partial Spearman rho given defocus. (Row A of the main
figure shows the partial value for particle no.)
Colour scales run from the 1st to the 99th percentile, except the skewed CTF fit resolution (5th-95th),
CTFFIND4 resolution (5th-90th; 80 failed fits sit at 716.8 A) and junk area (0-95th; 52% of micrographs
are 0). Grey points: no value (micrographs without reference picks).

    python3 scripts/fig_umap_supp.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

import fig_umap_router as u  # noqa: E402
import plot_timings as pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MM = u.MM
W = 180 * MM
PANEL = 1.42  # axes size (in)
COL_X = [0.32, 2.07, 3.82, 5.57]
ROW_H = PANEL + 0.62 + 0.62  # axes + title block + colour bar block

# (column, title, colour-bar label, scale factor, (low, high) colour-scale quantiles, unused)
METRICS = [
    ("defocus_um", "Defocus (µm)", "Defocus (µm)", 1, (0.01, 0.99), False),
    ("ctffind_df1_A", "CTFFIND4 defocus 1 (µm)", "Defocus 1 (µm)", 1e-4, (0.01, 0.99), False),
    ("ctf_fit_A", "CTF fit res. (Å)", "Resolution (Å)", 1, (0.05, 0.95), False),
    ("ctffind_resolution_A", "CTFFIND4 res. (Å)", "Resolution (Å)", 1, (0.05, 0.90), False),
    ("ctffind_cross_corr", "CTF cross-corr.", "Cross-correlation", 1, (0.01, 0.99), False),
    ("rel_ice_thickness", "Rel. ice thickness", "Rel. thickness", 1, (0.01, 0.99), False),
    ("junk_area_pct", "Junk area (%)", "Junk area (%)", 1, (0.0, 0.95), False),
    ("n_ref", "Particle no.", "Particles", 1, (0.01, 0.99), True),
    ("motion_px", "Full Frame\nMotion (px)", "Motion (px)", 1, (0.01, 0.99), False),
]


def sgn(v: float) -> str:
    return f"{v:+.2f}".replace("-", "−")


def metric_panel(col, title, cbar, scale, q, partial):
    def draw(ax, df):
        v = df[col] * scale
        miss = v.isna()
        if miss.any():
            ax.scatter(df.loc[miss, "real_umap_x"], df.loc[miss, "real_umap_y"], c="#d4d4d4",
                       s=u.point_size(), linewidths=0)
        d = df[~miss].assign(_v=v[~miss])
        rho = spearmanr(df[col], df["score_denoised"], nan_policy="omit")[0]
        sub = f"ρ denoised {sgn(rho)}"
        if col != "defocus_um":  # second line: partial rho given defocus
            sub += f"\nρ | defocus {sgn(u.partial_rho(df, col, 'score_denoised'))}"
        u.scatter_value(ax, d, "_v", Normalize(v.quantile(q[0]), v.quantile(q[1])), cbar, title, sub)
        return rho
    return draw


def main() -> None:
    pt.style()
    plt.rcParams.update({"font.size": u.FS, "axes.linewidth": 0.7, "savefig.bbox": None})
    u.COMPACT = True
    df = u.load()

    panels = [("prismPYP clusters", u.panel_clusters), ("Router, raw", u.panel_score_raw),
              ("Router, denoised", u.panel_score_den)]
    panels += [(m[1], metric_panel(*m)) for m in METRICS]
    n_rows = (len(panels) + 3) // 4
    H = n_rows * ROW_H + 0.1
    fig = plt.figure(figsize=(W, H))
    for i, (name, draw) in enumerate(panels):
        r, c = divmod(i, 4)
        u.AXIS_LABELS = c == 0
        y = H - 0.62 - PANEL - r * ROW_H
        ax = fig.add_axes([COL_X[c] / W, y / H, PANEL / W, PANEL / H])
        rho = draw(ax, df)
        if rho is not None:
            print(f"{name.replace(chr(10), ' '):28s} rho_den {rho:+.3f}")
        fig.text((COL_X[c] - 0.3) / W, (y + PANEL + 0.6) / H, chr(ord("a") + i), fontsize=10,
                 fontweight="bold", va="top")
    u.AXIS_LABELS = True
    out = ROOT / "results" / "figures"
    for ext in ("pdf", "svg"):
        fig.savefig(out / f"fig_umap_supp.{ext}")
    print(f"wrote {out / 'fig_umap_supp.pdf'}  ({W / MM:.0f} x {H / MM:.0f} mm)")
    plt.close(fig)


if __name__ == "__main__":
    main()
