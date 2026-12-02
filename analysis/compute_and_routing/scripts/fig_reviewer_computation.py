#!/usr/bin/env python3
"""Reviewer computation figure, built at final print size (180 mm wide).

  a)  UMAP of per-micrograph parameters                         (fig_umap_router)
  b)  Detection throughput, 1 x A30, all five pickers           (results/timings.csv, exp1)
  c)  GPU scaling 1-4 GPUs, PartiNet and crYOLO, vs ideal      (results/timings.csv, exp1)
  d)  End-to-end wall time, one merged chart                   (results/timings.csv, exp1-3)
  e)  Precision vs recall, all pickers                         (results/pick_scores_unflipped_20261116.csv,
                                                                PartiNet + PartiNet denoise from the
                                                                y-flip-corrected exp6 conf > 0.10 row)
  f)  PartiNet confidence threshold sweep                      (results/exp6_conf_scores_r250_flipfix.csv)
  g)  2D classes at selected thresholds                        (CryoSPARC P23 J103-J124)

2026-11-27 (user request): f) uses the y-flip-corrected sweep, e) moves only PartiNet + PartiNet denoise to
the matching corrected point (other e) points unchanged), panel letters lower case with bracket.

Writes results/figures/fig_reviewer_computation.{pdf,svg}.

    python3 scripts/fig_reviewer_computation.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import fig_umap_router  # noqa: E402
import plot_exp6_2d  # noqa: E402
import plot_exp6_pr  # noqa: E402
import plot_pick_scores  # noqa: E402
import plot_timings as pt  # noqa: E402
from panel_export import export_axes, save as save_panel  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MM = 1 / 25.4
W = 180 * MM  # final width (in)
INK, MUTED = plot_pick_scores.INK, plot_pick_scores.MUTED
COLORS, LABELS = pt.COLORS, pt.LABELS
FS = 7  # minimum text size (pt)
P_MAX = 0.7  # shared precision range for e) and f) (corrected f) peaks at 0.64)
F_THRESHOLDS = ["0.00", "0.10", "0.20", "0.40", "0.70"]
F_CLASSES = 10
# stage colours: one teal family (identity is carried by row labels, not colour)
STAGE = {"train": "#17302f", "denoise": "#9fd0cc", "detect": "#2b6f6a", "integrated": "#cfe8e6"}
N_MICS = 2484


def axes_in(fig, x, y, w, h):
    """Axes from inches (left, bottom, width, height)."""
    return fig.add_axes([x / W, y / fig.get_figheight(), w / W, h / fig.get_figheight()])


def letter(fig, x, y, s):
    fig.text(x / W, y / fig.get_figheight(), s, fontsize=10, fontweight="bold", va="top", ha="left")


# ---------------------------------------------------------------------------------------------
def panel_a(ax, rows):
    pts = []
    for m in pt.GPU_METHODS:
        r = [p for p in pt.ok_detect(rows, "exp1_raw_gpu", m) if p["gpus"] == 1]
        if r:
            pts.append((m, r[0]["micrographs_per_second"]))
    pts.sort(key=lambda p: p[1])
    for i, (m, v) in enumerate(pts):
        ax.plot([1e-2, v], [i, i], color="#e3e3e3", lw=0.8, zorder=0)
        ax.scatter(v, i, s=34, color=COLORS[m], zorder=3)
        ax.annotate(f"{v:.2g}" if v < 1 else f"{v:.1f}", (v, i), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=FS, color=INK)
    ax.set_yticks(range(len(pts)))
    ax.set_yticklabels([LABELS[m] for m, _ in pts])
    ax.tick_params(axis="y", length=0)
    ax.set_xscale("log")
    ax.set_xlim(1e-2, 200)
    ax.set_xticks([0.01, 0.1, 1, 10, 100])
    ax.set_xticklabels(["0.01", "0.1", "1", "10", "100"])
    ax.minorticks_off()
    ax.set_ylim(-0.6, len(pts) - 0.4)
    ax.set_xlabel("Micrographs/s\n(detection only, 1 × A30)")
    ax.spines["left"].set_visible(False)


def panel_b(ax, rows):
    for m in ("partinet", "cryolo"):
        r = sorted(pt.ok_detect(rows, "exp1_raw_gpu", m), key=lambda p: p["gpus"])
        g = np.array([p["gpus"] for p in r])
        v = np.array([p["micrographs_per_second"] for p in r])
        ax.plot(g, v, color=COLORS[m], marker=pt.MARKERS[m], ms=4, lw=1.5, zorder=2, label=LABELS[m])
    ax.set_yscale("log")
    ax.set_ylim(0.3, 100)
    ax.set_yticks([1, 10, 100])
    ax.set_yticklabels(["1", "10", "100"])
    ax.minorticks_off()
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlim(0.8, 4.2)
    ax.set_xlabel("GPUs (A30)")
    ax.set_ylabel("Micrographs/s")
    ax.legend(loc="center right", frameon=False, fontsize=FS, handlelength=1.6, borderaxespad=0.1,
              labelspacing=0.3)


def pipeline_rows(rows):
    h = lambda e, m, s: pt.stage_hours(rows, e, m, s) or 0.0  # noqa: E731
    recs = [
        ("PartiNet (CPU denoise)", [("denoise", h("exp2_pretrained_denoise", "partinet", "denoise"), ""),
                      ("detect", h("exp2_pretrained_denoise", "partinet", "detect"), "")]),
        ("crYOLO + JANNI (pretrained)", [("denoise", h("exp2_pretrained_denoise", "cryolo", "denoise"), ""),
                                         ("detect", h("exp2_pretrained_denoise", "cryolo", "detect"), "")]),
        ("crYOLO + JANNI (trained)", [("train", h("exp3_trained_denoise", "cryolo", "train"), ""),
                                      ("denoise", h("exp3_trained_denoise", "cryolo", "denoise"), ""),
                                      ("detect", h("exp3_trained_denoise", "cryolo", "detect"), "")]),
        ("Topaz (pretrained)", [("denoise", h("exp2_pretrained_denoise", "topaz", "denoise"), ""),
                                ("detect", h("exp2_pretrained_denoise", "topaz", "detect"), "")]),
        ("Topaz (trained)", [("train", h("exp3_trained_denoise", "topaz", "even_odd")
                              + h("exp3_trained_denoise", "topaz", "train"), ""),
                             ("denoise", h("exp3_trained_denoise", "topaz", "denoise"), ""),
                             ("detect", h("exp3_trained_denoise", "topaz", "detect"), "")]),
        ("CryoSegNet", [("integrated", h("exp1_raw_gpu", "cryosegnet", "detect"), "")]),
        ("CryoTransformer", [("integrated", h("exp1_raw_gpu", "cryotransformer", "detect"), "")]),
    ]
    return recs


def panel_c(ax, rows):
    recs = pipeline_rows(rows)
    for i, (name, stages) in enumerate(recs):
        left = 0.0
        for stage, hrs, tag in stages:
            if hrs <= 0:
                continue
            ax.barh(i, hrs, left=left, height=0.62, color=STAGE[stage], edgecolor="white", linewidth=0.5,
                    hatch="xxxx" if stage == "integrated" else None)
            if tag:
                ax.text(left + hrs / 2, i, tag, ha="center", va="center", fontsize=FS - 1, color=INK)
            left += hrs
        ax.text(left + 0.4, i, f"{N_MICS / (left * 3600):.2f}/s", va="center", fontsize=FS, color=INK)
    ax.set_yticks(range(len(recs)))
    ax.set_yticklabels([r[0] for r in recs])
    ax.invert_yaxis()
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 22)
    ax.set_xticks([0, 5, 10, 15, 20])
    ax.set_xlabel("End-to-end wall time (h)\n2,484 micrographs")
    ax.spines["left"].set_visible(False)
    handles = [Patch(facecolor=STAGE["train"], label="Training"),
               Patch(facecolor=STAGE["denoise"], label="Denoise"),
               Patch(facecolor=STAGE["detect"], label="Detect"),
               Patch(facecolor=STAGE["integrated"], hatch="xxxx", edgecolor="white",
                     label="Denoise + detect")]
    ax.legend(handles=handles, loc="upper right", bbox_to_anchor=(1.08, 1.0), frameon=False, fontsize=FS,
              ncol=1, handlelength=1.0,
              handletextpad=0.4, borderaxespad=0.0, labelspacing=0.25)


# ---------------------------------------------------------------------------------------------
def iso_f1(ax):
    for f in (0.2, 0.3, 0.4, 0.5):
        r = np.linspace(f / (2 - f) + 1e-4, 1.0, 300)
        p = f * r / (2 * r - f)
        keep = p <= P_MAX + 0.02
        ax.plot(r[keep], p[keep], color="#cfcfcf", lw=0.6, ls="--", zorder=0)
        ax.text(f * P_MAX / (2 * P_MAX - f), P_MAX + 0.006, f"{f:.1f}", fontsize=FS - 0.5, color=MUTED,
                va="bottom", ha="center")
    ax.text(0.035, P_MAX + 0.006, "F1", fontsize=FS - 0.5, color=MUTED, va="bottom", ha="center")


D_LABELS = {
    "partinet_raw": ("PartiNet (raw)", (0, 14), "center"),
    "partinet_topaz": ("PartiNet + Topaz denoise", (6, 0), "left"),
    "partinet_denoise": ("PartiNet + PartiNet denoise", (4, 10), "right"),
    "partinet_cryosparc": ("PartiNet + CryoSPARC denoise", (-4, -9), "center"),
    "partinet_janni": ("PartiNet + JANNI", (6, -2), "left"),
    "cryosegnet": ("CryoSegNet", (6, -2), "left"),
    "cryolo_trained_denoise": ("crYOLO + JANNI (trained)", (0, -9), "center"),
    "cryolo_raw": ("crYOLO", (-16, 16), "right", True),
    "cryotransformer": ("CryoTransformer", (6, 26), "center", True),
    "cryolo_pretrained_denoise": ("crYOLO + JANNI\n(pretrained)", (-50, -30), "right", True),
    "topaz_raw": ("Topaz", (-26, 0), "right", True),
    "topaz_pretrained_denoise": ("Topaz + Topaz denoise\n(pretrained ≈ trained)", (-22, -24), "center", True),
    "topaz_trained_denoise": None,
}
E_LABELS = {
    0.00: ((-5, 7), "right"),
    0.05: ((-6, -8), "right"),
    0.10: ((-55, -58), "center"),
    0.15: ((0, 8), "center"),
    0.20: ((0, 8), "center"),
    0.30: ((8, 11), "left"),
    0.50: ((24, -26), "left"),
    0.70: ((16, -62), "left"),
    0.90: ((28, -24), "left"),
}


def with_labels(module, attr, labels, fn, *args):
    saved = dict(getattr(module, attr))
    getattr(module, attr).clear()
    getattr(module, attr).update(labels)
    try:
        fn(*args)
    finally:
        getattr(module, attr).clear()
        getattr(module, attr).update(saved)


def fig5_pipelines():
    """fig5's pipelines only. pick_scores.csv also holds exp7 grid rows, which fig 6 of the grid plots."""
    import csv
    import tempfile

    src = ROOT / "results" / "pick_scores_unflipped_20261116.csv"  # the values panel e) has shown since 2026-11-13
    with src.open(newline="") as f:
        reader = csv.DictReader(f)
        keep = [r for r in reader
                if r["run"] in plot_pick_scores.EXCLUDED
                or plot_pick_scores.REPLICATE_RE.sub("", r["run"]) in plot_pick_scores.PIPELINES]
        fields = reader.fieldnames
    # PartiNet + PartiNet denoise -> the corrected point, identical to panel f) at conf > 0.10
    with (ROOT / "results" / "pick_scores.csv").open(newline="") as f:
        new = next(r for r in csv.DictReader(f) if r["run"] == "partinet_denoise_j99")
    hits = [r for r in keep if r["run"] == "partinet_denoise"]
    assert len(hits) == 1, hits
    hits[0].update({k: new[k] for k in fields if k in new and k != "run"})
    with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="", delete=False) as tmp:
        w = csv.DictWriter(tmp, fieldnames=fields)
        w.writeheader()
        w.writerows(keep)
    try:
        return plot_pick_scores.load_pipelines(Path(tmp.name))
    finally:
        Path(tmp.name).unlink()


def panel_d(ax):
    pipes = fig5_pipelines()
    orig = plot_pick_scores.draw_iso_f1
    plot_pick_scores.draw_iso_f1 = iso_f1
    try:
        with_labels(plot_pick_scores, "PR_LABELS", D_LABELS, plot_pick_scores.plot_pr, ax, pipes)
    finally:
        plot_pick_scores.draw_iso_f1 = orig
    ax.set_title("", loc="left")
    ax.set_ylim(0, P_MAX)
    ax.set_xlim(0, 1.02)


def panel_e(ax):
    rows = plot_exp6_pr.load(ROOT / "results" / "exp6_conf_scores_r250_flipfix.csv")
    orig_pmax, orig_iso = plot_exp6_pr.P_MAX, plot_exp6_pr.draw_iso_f1
    plot_exp6_pr.P_MAX, plot_exp6_pr.draw_iso_f1 = P_MAX, iso_f1
    try:
        with_labels(plot_exp6_pr, "PR_LABELS", E_LABELS, plot_exp6_pr.plot_pr, ax, rows)
    finally:
        plot_exp6_pr.P_MAX, plot_exp6_pr.draw_iso_f1 = orig_pmax, orig_iso
    best = max(rows, key=lambda r: r["f1"])
    for t in ax.texts:  # second line on the best-F1 label ties E to D
        if t.get_text().startswith(f"t = {best['t']:.2f}"):
            t.set_linespacing(1.3)
    ax.set_title("", loc="left")
    ax.set_ylabel("")
    ax.set_xlim(0, 1.02)
    leg = ax.get_legend()
    leg.get_texts()[0].set_text("Threshold with 2D classification")


# ---------------------------------------------------------------------------------------------
def min_font(fig, size):
    for t in fig.findobj(matplotlib.text.Text):
        if t.get_text() and t.get_fontsize() < size:
            t.set_fontsize(size)


UMAP_W = 1.0       # compact UMAP panel size (in)
UMAP_X0 = 0.3      # left edge of the first UMAP panel (room for "UMAP 2")
UMAP_TOP = 0.55    # title + two-line subtitle block above each UMAP panel
UMAP_BOTTOM = 0.62  # x label + colour bar below


def umap_row(fig, y_axes: float, df) -> None:
    """Six compact UMAP panels side by side, axes bottom at y_axes (in)."""
    gap = (W - UMAP_X0 - 6 * UMAP_W - 0.05) / 5
    for i, (_, _, draw) in enumerate(fig_umap_router.PANELS):
        fig_umap_router.AXIS_LABELS = i == 0
        ax = axes_in(fig, UMAP_X0 + i * (UMAP_W + gap), y_axes, UMAP_W, UMAP_W)
        draw(ax, df)
    fig_umap_router.AXIS_LABELS = True


def main() -> None:
    pt.style()
    plt.rcParams.update({"font.size": FS, "axes.labelsize": 8, "xtick.labelsize": FS, "ytick.labelsize": FS,
                         "legend.fontsize": FS, "axes.linewidth": 0.7, "xtick.major.width": 0.7,
                         "ytick.major.width": 0.7, "savefig.bbox": None})
    timing = pt.load_csv(ROOT / "results" / "timings.csv")
    rows_2d = plot_exp6_2d.load_rows(F_THRESHOLDS)
    fig_umap_router.COMPACT = True
    umap_df = fig_umap_router.load()

    # vertical budget (in), top to bottom
    umap_h = 0.15 + UMAP_TOP + UMAP_W + UMAP_BOTTOM
    row1_h, row2_h = 1.55, 2.7
    label_w = 1.05
    cell = (W - 0.1 - label_w) / F_CLASSES
    f_h = len(rows_2d) * (cell + 0.16)
    H = umap_h + 0.2 + row1_h + 0.8 + row2_h + 0.6 + f_h + 0.05
    fig = plt.figure(figsize=(W, H))

    umap_row(fig, H - 0.15 - UMAP_TOP - UMAP_W, umap_df)
    letter(fig, 0.0, H - 0.02, "a)")

    top1 = H - umap_h
    y1 = top1 - 0.2 - row1_h  # bottom of the timing row axes
    panel_a(axes_in(fig, 0.9, y1, 0.95, row1_h), timing)
    panel_b(axes_in(fig, 2.55, y1, 0.95, row1_h), timing)
    panel_c(axes_in(fig, 5.08, y1, 1.6, row1_h), timing)
    letter(fig, 0.0, top1 - 0.02, "b)")
    letter(fig, 2.1, top1 - 0.02, "c)")
    letter(fig, 3.62, top1 - 0.02, "d)")

    y2 = y1 - 0.8 - row2_h
    panel_d(axes_in(fig, 0.42, y2, 3.15, row2_h))
    panel_e(axes_in(fig, 3.95, y2, 3.05, row2_h))
    letter(fig, 0.0, y2 + row2_h + 0.3, "e)")
    letter(fig, 3.7, y2 + row2_h + 0.3, "f)")

    f_top = y2 - 0.6
    letter(fig, 0.0, f_top + 0.28, "g)")
    fig.text(0.25 / W, (f_top + 0.12) / H,
             f"Top {F_CLASSES} of 50 CryoSPARC 2D classes by particle count (count below each); box 307 Å",
             fontsize=FS, color=MUTED, va="center")
    plot_exp6_2d.draw_grid(fig, 0.1, f_top, W - 0.1, rows_2d, F_CLASSES, 48, label_w=label_w,
                           count_fs=FS, label_fs=7.5)

    min_font(fig, FS - 0.5)
    out = Path(__import__("os").environ.get("FIG_OUT", ROOT / "results" / "figures"))
    for ext in ("pdf", "svg"):
        fig.savefig(out / f"fig_reviewer_computation.{ext}")
        print(f"wrote {out / f'fig_reviewer_computation.{ext}'}")
    print(f"size {W / MM:.0f} x {H / MM:.0f} mm")
    plt.close(fig)
    export_panels(timing, rows_2d, umap_df, row1_h, row2_h, label_w)


def export_panels(timing, rows_2d, umap_df, row1_h, row2_h, label_w) -> None:
    """Each panel as its own PDF, same physical size as in the composite (no panel letter)."""
    def fixed(draw):
        def run(ax):
            draw(ax)
            min_font(ax.figure, FS - 0.5)
        return run

    for i, (_, name, draw) in enumerate(fig_umap_router.PANELS, start=1):
        fig_umap_router.AXIS_LABELS = i == 1
        export_axes(fixed(lambda ax, d=draw: d(ax, umap_df)), UMAP_W, UMAP_W,
                    f"fig_A{i}_{name.split('_', 2)[2]}")
    fig_umap_router.AXIS_LABELS = True
    export_axes(fixed(lambda ax: panel_a(ax, timing)), 0.95, row1_h, "fig_B_throughput")
    export_axes(fixed(lambda ax: panel_b(ax, timing)), 0.95, row1_h, "fig_C_gpu_scaling")
    export_axes(fixed(lambda ax: panel_c(ax, timing)), 1.6, row1_h, "fig_D_wall_time")
    export_axes(fixed(panel_d), 3.15, row2_h, "fig_E_precision_recall")
    export_axes(fixed(panel_e), 3.05, row2_h, "fig_F_threshold_sweep")

    cell = (W - 0.1 - label_w) / F_CLASSES
    f_h = len(rows_2d) * (cell + 0.16)
    fig = plt.figure(figsize=(W, f_h + 0.35))
    fig.text(0.25 / W, (f_h + 0.22) / fig.get_figheight(),
             f"Top {F_CLASSES} of 50 CryoSPARC 2D classes by particle count (count below each); box 307 Å",
             fontsize=FS, color=MUTED, va="center")
    plot_exp6_2d.draw_grid(fig, 0.1, f_h + 0.05, W - 0.1, rows_2d, F_CLASSES, 48, label_w=label_w,
                           count_fs=FS, label_fs=7.5)
    min_font(fig, FS - 0.5)
    save_panel(fig, "fig_G_2d_classes")


if __name__ == "__main__":
    main()
