"""Export single panels at the same physical size they have in a composite figure.

Each panel gets its own figure with the axes at exactly (w, h) inches; the PDF is cropped tight around
the drawn content, so it can be placed at 100% scale in a layout program (Affinity Designer, Illustrator).
Text stays text (pdf.fonttype 42 is set by plot_timings.style()).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import matplotlib.pyplot as plt

PANEL_DIR = Path(__file__).resolve().parents[1] / "results" / "figures" / "reviewer_panels"
PAD = 2.0  # generous canvas margin (in); trimmed by bbox_inches="tight"


def export_axes(draw: Callable[[plt.Axes], None], w: float, h: float, name: str) -> Path:
    fig = plt.figure(figsize=(w + 2 * PAD, h + 2 * PAD))
    W, H = fig.get_figwidth(), fig.get_figheight()
    ax = fig.add_axes([PAD / W, PAD / H, w / W, h / H])
    draw(ax)
    return save(fig, name)


def save(fig: plt.Figure, name: str) -> Path:
    PANEL_DIR.mkdir(parents=True, exist_ok=True)
    path = PANEL_DIR / f"{name}.pdf"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
    print(f"wrote {path}")
    return path
