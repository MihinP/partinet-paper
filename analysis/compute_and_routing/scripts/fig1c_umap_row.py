#!/usr/bin/env python3
"""Main figure 1, panel c: five of the six prismPYP UMAP panels of fig_reviewer_computation (panel A) as one row (raw-model router panel left out),
sized to drop into main_1_architecture.pdf (Affinity Designer page, 475.7 pt wide).

Same data and drawing as fig_umap_router.py (compact mode). Text is Arial to match the main figure: the SVG
keeps text as text with font-family Arial (edit in Affinity); the PDF embeds Liberation Sans (metric-compatible
with Arial) where Arial is not installed. No panel letter: add "c)" in Affinity in the same style as a) and b).

    python3 scripts/fig1c_umap_row.py   ->  results/figures/main1/fig1c_umap_row.{pdf,svg}
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import fig_umap_router as fu  # noqa: E402
import plot_timings as pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "figures" / "main1"
PT = 1 / 72
W = 475.7 * PT        # main_1_architecture.pdf page width (in)
X0 = 0.30             # room for "UMAP 2" on the first panel
GAP = 0.15            # between panels (keeps neighbouring colour-bar end labels apart)
SKIP = {"umap_B_router_raw"}  # raw-model router panel dropped from the main figure (2026-11-16)
N = 6 - len(SKIP)
PANEL = (W - X0 - 0.04 - (N - 1) * GAP) / N
TOP = 0.50            # title + two-line subtitle
BOTTOM = 0.60         # "UMAP 1" + colour bar
FS = 7.0              # minimum print size; panel a) body text is larger


TITLES = {  # short bold titles; the compact subtitle line stays as in fig_reviewer_computation
    "clusters": "prismPYP clusters", "raw": "Router (raw)", "den": "Router (denoised)",
    "defocus": "Defocus", "particles": "Particle no.", "motion": "Motion",
}


def arial_metric_fonts() -> None:
    """Register Liberation Sans (Arial metrics) when the system has it but matplotlib's cache does not."""
    from matplotlib import font_manager as fm
    for f in Path("/usr/share/fonts/liberation-sans").glob("*.ttf"):
        fm.fontManager.addfont(str(f))


def main() -> None:
    pt.style()
    arial_metric_fonts()
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
        "font.size": FS, "axes.linewidth": 0.6, "savefig.bbox": None, "svg.fonttype": "none",
        "pdf.fonttype": 42,
    })
    fu.COMPACT = True
    fu.FS = FS
    fu.TITLES = {k: (v, v) for k, v in TITLES.items()}
    df = fu.load()
    H = TOP + PANEL + BOTTOM
    fig = plt.figure(figsize=(W, H))
    for i, (_, _, draw) in enumerate(p for p in fu.PANELS if p[1] not in SKIP):
        fu.AXIS_LABELS = i == 0
        ax = fig.add_axes([(X0 + i * (PANEL + GAP)) / W, BOTTOM / H, PANEL / W, PANEL / H])
        draw(ax, df)
        ax._left_title.set_fontsize(7.5)
        ax._left_title.set_fontweight("bold")
    fu.AXIS_LABELS = True
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "fig1c_umap_row.pdf")
    fig.savefig(OUT / "fig1c_umap_row.svg")
    plt.close(fig)
    svg = OUT / "fig1c_umap_row.svg"  # Affinity should set the text in Arial, not the fallback font
    svg.write_text(svg.read_text().replace("Liberation Sans", "Arial").replace("DejaVu Sans", "Arial"))
    print(f"wrote {OUT}/fig1c_umap_row.{{pdf,svg}}  {W / PT:.1f} x {H / PT:.1f} pt, panels {PANEL / PT:.1f} pt")


if __name__ == "__main__":
    main()
