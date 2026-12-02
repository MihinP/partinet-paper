#!/usr/bin/env python3
"""prismPYP real-space UMAP of the 2,484 EMPIAR-10676 micrographs, coloured by cluster, PartiNet router
score (raw and denoised model, shared 0-1 scale), defocus, reference particle count (apoF_set2_data.star;
grey = no reference picks) and motion, with Spearman rho between each metric and the router score of both
models (particle count: partial rho given defocus). Built at 180 mm wide; each panel is also exported on its
own (results/figures/reviewer_panels/umap_*.pdf).

Sources (both survived the scratch purge):
  exp1_raw_gpu/partinet/gpu4/analysis/router_umap_data.csv     UMAP, clusters, CTF, motion, raw-model score
  exp2_pretrained_denoise/partinet/detect/easy_hard_micrographs.csv   denoised-model score

    python3 scripts/fig_umap_router.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
import matplotlib.patheffects as pe  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize  # noqa: E402
from scipy.stats import rankdata, spearmanr  # noqa: E402

import plot_timings as pt  # noqa: E402
import score_picks  # noqa: E402
from panel_export import export_axes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "exp1_raw_gpu/partinet/gpu4/analysis/router_umap_data.csv"
DEN = ROOT / "exp2_pretrained_denoise/partinet/detect/easy_hard_micrographs.csv"
MM = 1 / 25.4
W = 180 * MM
FS = 7
INK, MUTED = "#333333", "#6b6b6b"
# validated categorical palette (8 slots, light surface); clusters 8 and 9 reuse the hue of the cluster
# farthest away in UMAP space, and every cluster carries a direct number label (composite encoding)
CAT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
# single-hue sequential ramp (light -> dark blue)
SEQ = LinearSegmentedColormap.from_list(
    "blue", ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"])
PANEL_W = 1.95  # UMAP axes size (in)
CBAR_H = 0.07
# Compact mode: six panels in one row of another figure (fig_reviewer_computation.py) - short titles,
# two-line rho, 3 colour-bar ticks, UMAP axis labels only where AXIS_LABELS is True, smaller points.
COMPACT = False
AXIS_LABELS = True
TITLES = {  # full, compact
    "clusters": ("prismPYP clusters", "prismPYP clusters"),
    "raw": ("Router score, raw model", "Router, raw model"),
    "den": ("Router score, denoised model", "Router, denoised"),
    "defocus": ("Average defocus (µm)", "Defocus (µm)"),
    "particles": ("Reference particle no.", "Particle no."),
    "motion": ("Full Frame Motion (px)", "Full Frame\nMotion (px)"),
}


def t(key: str) -> str:
    return TITLES[key][1 if COMPACT else 0]


def point_size() -> float:
    return 0.9 if COMPACT else 2.2


def load() -> pd.DataFrame:
    raw = pd.read_csv(RAW)
    den = pd.read_csv(DEN)[["uid", "score"]].rename(columns={"score": "score_denoised"})
    df = raw.rename(columns={"score": "score_raw"}).merge(den, on="uid", how="inner", validate="1:1")
    if len(df) != 2484:
        raise SystemExit(f"expected 2484 micrographs after merge, got {len(df)}")
    ref = score_picks.load_reference(score_picks.REF_STAR)  # published apoF picks, per micrograph
    df["n_ref"] = df["micrograph"].map(lambda m: len(ref.get(score_picks.mic_key(m.replace(".png", ".mrc")), [])) or np.nan)
    return df.sample(frac=1.0, random_state=0).reset_index(drop=True)  # random draw order


def cluster_colors(df: pd.DataFrame) -> dict[int, str]:
    clusters = sorted(df["real_cluster"].unique())
    cent = df.groupby("real_cluster")[["real_umap_x", "real_umap_y"]].mean()
    colors = {c: CAT[i] for i, c in enumerate(clusters[: len(CAT)])}
    for c in clusters[len(CAT):]:  # reuse the hue of the farthest cluster
        d = ((cent.loc[clusters[: len(CAT)]] - cent.loc[c]) ** 2).sum(axis=1)
        far = d.idxmax()
        colors[c] = colors[far]
    return colors


def umap_axes(ax: plt.Axes) -> None:
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    if AXIS_LABELS:
        ax.set_xlabel("UMAP 1", fontsize=FS, labelpad=2)
        ax.set_ylabel("UMAP 2", fontsize=FS, labelpad=2)
    ax.set_aspect("equal", adjustable="datalim")


def title(ax: plt.Axes, main: str, sub: str = "") -> None:
    lines = 2 if COMPACT else sub.count("\n") + 1  # compact: same title height in every panel
    ax.set_title(main, fontsize=8, loc="left", pad=4 + 10 * lines if sub else 4, color=INK)
    if sub:
        ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=FS, color=MUTED, va="bottom", ha="left")


def rho_text(df: pd.DataFrame, col: str) -> str:
    r_den = spearmanr(df[col], df["score_denoised"])[0]
    sgn = lambda v: f"{v:+.2f}".replace("-", "\u2212")  # noqa: E731
    if COMPACT:
        return f"ρ denoised {sgn(r_den)}"
    return f"Spearman ρ, denoised router: {sgn(r_den)}"


def partial_rho(df: pd.DataFrame, x: str, y: str, z: str = "defocus_um") -> float:
    """Spearman partial correlation of x and y given z (rank residuals)."""
    d = df.dropna(subset=[x, y, z])
    X, Y, Z = (rankdata(d[c]) for c in (x, y, z))
    res = lambda a: a - np.polyval(np.polyfit(Z, a, 1), Z)  # noqa: E731
    return float(np.corrcoef(res(X), res(Y))[0, 1])


def rho_partial_text(df: pd.DataFrame, col: str) -> str:
    r_den = partial_rho(df, col, "score_denoised")
    sgn = lambda v: f"{v:+.2f}".replace("-", "\u2212")  # noqa: E731
    if COMPACT:
        return f"ρ denoised {sgn(r_den)}"
    return f"Spearman ρ, denoised router: {sgn(r_den)}"


def colorbar(ax: plt.Axes, norm, cmap, label: str, ticks=None) -> None:
    pos = ax.get_position()
    fig = ax.figure
    gap = (0.12 if not AXIS_LABELS else 0.27) if COMPACT else 0.36
    cax = fig.add_axes([pos.x0, pos.y0 - (gap + CBAR_H) / fig.get_figheight(), pos.width,
                        CBAR_H / fig.get_figheight()])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=FS, length=2, pad=1)
    if ticks is not None:
        ticks = ticks[::2] if COMPACT and len(ticks) > 3 else ticks
        cb.set_ticks(ticks)
        cb.set_ticklabels([f"{v:g}" for v in ticks])
    elif COMPACT:
        cb.locator = matplotlib.ticker.MaxNLocator(3)
        cb.update_ticks()
    cb.set_label(label, fontsize=FS, labelpad=1, color=INK)


def scatter_value(ax, df, col, norm, label, main, sub, ticks=None):
    ax.scatter(df["real_umap_x"], df["real_umap_y"], c=df[col], cmap=SEQ, norm=norm, s=point_size(),
               linewidths=0, rasterized=False)
    umap_axes(ax)
    title(ax, main, sub)
    colorbar(ax, norm, SEQ, label, ticks)


def panel_clusters(ax, df):
    colors = cluster_colors(df)
    ax.scatter(df["real_umap_x"], df["real_umap_y"], c=df["real_cluster"].map(colors), s=point_size(),
               linewidths=0)
    cent = df.groupby("real_cluster")[["real_umap_x", "real_umap_y"]].median()
    for c, (x, y) in cent.iterrows():
        ax.text(x, y, str(c), fontsize=7 if COMPACT else 7.5, fontweight="bold", color=INK, ha="center",
                va="center", path_effects=[pe.withStroke(linewidth=2.0, foreground="white")])
    umap_axes(ax)
    n = df["real_cluster"].nunique()
    title(ax, t("clusters"), f"{n} clusters\n(real space)" if COMPACT
          else f"{n} clusters, real-space embedding")


def panel_score_raw(ax, df):
    lo, hi = df["score_raw"].min(), df["score_raw"].max()
    scatter_value(ax, df, "score_raw", Normalize(0, 1), "Router score", t("raw"),
                  f"{lo:.2f}–{hi:.2f} only\nno routing" if COMPACT
                  else f"spans only {lo:.2f}–{hi:.2f}: no routing", ticks=[0, 0.25, 0.5, 0.75, 1])


def panel_score_den(ax, df):
    lo, hi = df["score_denoised"].min(), df["score_denoised"].max()
    scatter_value(ax, df, "score_denoised", Normalize(0, 1), "Router score", t("den"),
                  f"spans {lo:.2f}–{hi:.2f}", ticks=[0, 0.25, 0.5, 0.75, 1])


def panel_defocus(ax, df):
    v = df["defocus_um"]
    scatter_value(ax, df, "defocus_um", Normalize(v.quantile(0.01), v.quantile(0.99)), "Defocus (µm)",
                  t("defocus"), rho_text(df, "defocus_um"))


def panel_particles(ax, df):
    # rho: partial Spearman given defocus (defocus and particle count co-vary, +0.28, and mask the effect)
    miss = df["n_ref"].isna()  # micrographs with no reference picks: grey, underneath
    ax.scatter(df.loc[miss, "real_umap_x"], df.loc[miss, "real_umap_y"], c="#d4d4d4", s=point_size(),
               linewidths=0)
    v = df["n_ref"]
    scatter_value(ax, df[~miss], "n_ref", Normalize(v.quantile(0.01), v.quantile(0.99)), "Particles",
                  t("particles"), rho_partial_text(df, "n_ref"))


def panel_motion(ax, df):
    v = df["motion_px"]
    scatter_value(ax, df, "motion_px", Normalize(v.quantile(0.01), v.quantile(0.99)), "Motion (px)",
                  t("motion"), rho_text(df, "motion_px"))


PANELS = [
    ("A", "umap_A_clusters", panel_clusters),
    ("B", "umap_B_router_raw", panel_score_raw),
    ("C", "umap_C_router_denoised", panel_score_den),
    ("D", "umap_D_defocus", panel_defocus),
    ("E", "umap_E_particles", panel_particles),
    ("F", "umap_F_motion", panel_motion),
]


def main() -> None:
    pt.style()
    plt.rcParams.update({"font.size": FS, "axes.linewidth": 0.7, "savefig.bbox": None})
    df = load()
    for col in ("defocus_um", "motion_px"):
        print(col, rho_text(df, col))
    print("n_ref (given defocus)", rho_partial_text(df, "n_ref"), f"[{df['n_ref'].notna().sum()} micrographs]")

    col_x = [0.25, 2.6, 4.95]
    row_h = PANEL_W + 0.55 + 0.75  # axes + titles + colorbar block
    H = 2 * row_h + 0.15
    fig = plt.figure(figsize=(W, H))
    for i, (letter, _, draw) in enumerate(PANELS):
        r, c = divmod(i, 3)
        y = H - 0.6 - PANEL_W - r * row_h
        ax = fig.add_axes([col_x[c] / W, y / H, PANEL_W / W, PANEL_W / H])
        draw(ax, df)
        fig.text((col_x[c] - 0.22) / W, (y + PANEL_W + 0.52) / H, letter, fontsize=10, fontweight="bold",
                 va="top")
    out = ROOT / "results" / "figures"
    for ext in ("pdf", "svg"):
        fig.savefig(out / f"fig_umap_router.{ext}")
        print(f"wrote {out / f'fig_umap_router.{ext}'}  ({W / MM:.0f} x {H / MM:.0f} mm)")
    plt.close(fig)

    for _, name, draw in PANELS:
        export_axes(lambda ax, d=draw: d(ax, df), PANEL_W, PANEL_W, name.replace("umap_", "umap_large_", 1))


if __name__ == "__main__":
    main()
