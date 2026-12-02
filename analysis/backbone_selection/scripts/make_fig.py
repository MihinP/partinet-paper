"""fig_backbone (a: val mAP50 vs epoch, b: train/val/test mAP50, c: summary table) + standalone supp_table3.pdf.

Test metrics exclude the 18jam15a dataset for ALL configs (labels suspect: every config scores ~0 mAP50).
Test CIs: stratified (per held-out dataset) micrograph bootstrap, n=2000, seed 0, same resamples for all configs.
Table style matches cryoppp_ablation/cryoPPP.pdf: Arial-metric sans, centred, bold header + first column,
no vertical rules, thin horizontal rules, best value per column underlined.
The bootstrap is cached in results/fig_backbone_table.csv; set RECOMPUTE=1 to redo it.
"""
import json
import multiprocessing as mp
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

import analyze as A
from common import LABEL, ORDER, RESULTS, run_dir

EXCL = "18jam15a"
TABLE_CSV = RESULTS / "fig_backbone_table.csv"
FONT_DIR = "/usr/share/fonts/liberation-sans"  # metric-compatible with Arial
for f in ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"):
    if os.path.exists(os.path.join(FONT_DIR, f)):
        fm.fontManager.addfont(os.path.join(FONT_DIR, f))
plt.rcParams.update({"font.family": "Liberation Sans", "pdf.fonttype": 42, "ps.fonttype": 42})

_D, _W = None, None


def _boot(b):
    return [A.weighted_ap(_D[c], _W[b]) for c in ORDER]


def compute_table():
    global _D, _W
    e1 = {(c, s): json.load(open(RESULTS / f"{c}_{s}.json")) for c in ORDER for s in ("train_sub", "val")}
    bench = {c: json.load(open(RESULTS / f"{c}_bench.json")) for c in ORDER}
    D = {c: A.load_npz(c, "test") for c in ORDER}
    groups = D[ORDER[0]]["groups"]
    keep = groups != EXCL
    test = np.array([A.weighted_ap(D[c], keep.astype(float)) for c in ORDER])
    rng = np.random.default_rng(A.SEED)
    gidx = [np.where(groups == g)[0] for g in np.unique(groups[keep])]
    W = np.zeros((A.N_BOOT, len(groups)))
    for b in range(A.N_BOOT):
        for ix in gidx:
            np.add.at(W[b], rng.choice(ix, size=len(ix), replace=True), 1)
    _D, _W = D, W
    with mp.get_context("fork").Pool(int(os.environ.get("SLURM_CPUS_PER_TASK", 4))) as pool:
        boot = np.array(pool.map(_boot, range(A.N_BOOT), chunksize=25))
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
    tr = np.array([e1[(c, "train_sub")]["mAP50"] for c in ORDER])
    va = np.array([e1[(c, "val")]["mAP50"] for c in ORDER])
    tab = pd.DataFrame({
        "Config": [LABEL[c] for c in ORDER],
        "Params (M)": [bench[c]["params_M"] for c in ORDER],
        "GFLOPs": [bench[c]["gflops"] for c in ORDER],
        "Input": [bench[c]["img_size"] for c in ORDER],
        "FPS": [1000 / bench[c]["fwd_ms_median"] for c in ORDER],
        "Train mAP50": tr, "Val mAP50": va, "Test mAP50": test, "Test CI lo": lo, "Test CI hi": hi,
        "Train-Val": tr - va, "Val-Test": va - test, "n_test_micrographs": int(keep.sum())})
    tab.to_csv(TABLE_CSV, index=False)
    return tab


# (header, formatter, best: "max" | "min" | None)
COLS = [
    ("Configuration", lambda r: r["Config"], None),
    ("Params (M)", lambda r: f"{r['Params (M)']:.1f}", "min"),
    ("GFLOPs", lambda r: f"{r['GFLOPs']:.0f}", "min"),
    ("Input (px)", lambda r: f"{int(r['Input'])}", None),
    ("Throughput\n(micrographs/s)", lambda r: f"{r['FPS']:.1f}", "max"),
    ("Inference\nmemory (GB)", lambda r: f"{r['Infer mem']:.2f}", "min"),
    ("Training\nmemory (GB/GPU)", lambda r: f"{r['Train mem']:.1f}", "min"),
    ("Train\nmAP@0.5", lambda r: f"{r['Train mAP50']:.3f}", "max"),
    ("Val\nmAP@0.5", lambda r: f"{r['Val mAP50']:.3f}", "max"),
    ("Test mAP@0.5\n[95% CI]", lambda r: f"{r['Test mAP50']:.3f} [{r['Test CI lo']:.3f}, {r['Test CI hi']:.3f}]", "max"),
    ("Train–Val\ngap", lambda r: f"{r['Train-Val']:.3f}", "min"),
    ("Val–Test\ngap", lambda r: f"{r['Val-Test']:.3f}", "min"),
]
SORT_KEY = {"Params (M)": "Params (M)", "GFLOPs": "GFLOPs", "Throughput\n(micrographs/s)": "FPS",
            "Inference\nmemory (GB)": "Infer mem", "Training\nmemory (GB/GPU)": "Train mem",
            "Train\nmAP@0.5": "Train mAP50", "Val\nmAP@0.5": "Val mAP50", "Test mAP@0.5\n[95% CI]": "Test mAP50",
            "Train–Val\ngap": "Train-Val", "Val–Test\ngap": "Val-Test"}
WIDTHS = np.array([1.35, 0.85, 0.75, 0.75, 1.25, 0.95, 1.25, 0.85, 0.85, 1.75, 0.85, 0.85])


def draw_table(fig, ax, tab, fontsize=9):
    """CryoPPP style, drawn with plain text + rules (full control over rules and underlines)."""
    ax.set_axis_off()
    x_edges = np.concatenate([[0], np.cumsum(WIDTHS)]) / WIDTHS.sum()
    xc = (x_edges[:-1] + x_edges[1:]) / 2
    n = len(tab)
    h_head, h_row = 0.20, 0.8 / n  # axes fractions
    y_rules = [1.0 - h_head - i * h_row for i in range(n + 1)]
    rule = dict(color="black", lw=0.6, transform=ax.transAxes, clip_on=False)
    for y in y_rules:  # rule under header, between rows, and at the bottom (as in cryoPPP.pdf)
        ax.add_line(Line2D([0, 1], [y, y], **rule))
    for j, (hdr, _, _) in enumerate(COLS):
        ax.text(xc[j], 1.0 - h_head / 2, hdr, ha="center", va="center", fontsize=fontsize, fontweight="bold",
                transform=ax.transAxes, linespacing=1.15)
    best = {}
    for hdr, _, mode in COLS:
        if mode:
            v = tab[SORT_KEY[hdr]].round(3 if "mAP" in hdr or "gap" in hdr else 2 if "Inference" in hdr else 1)
            best[hdr] = set(np.where(v == (v.max() if mode == "max" else v.min()))[0])
    underline = []
    for i, (_, r) in enumerate(tab.iterrows()):
        y = 1.0 - h_head - (i + 0.5) * h_row
        for j, (hdr, fmt, _) in enumerate(COLS):
            t = ax.text(xc[j], y, fmt(r), ha="center", va="center", fontsize=fontsize, transform=ax.transAxes,
                        fontweight="bold" if j == 0 else "normal")
            if i in best.get(hdr, ()):
                underline.append(t)
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    inv = ax.transAxes.inverted()
    for t in underline:
        bb = t.get_window_extent(rend)
        # underline only the point estimate for the CI column (text before " [")
        s = t.get_text()
        frac = (len(s.split(" [")[0]) / len(s)) if " [" in s else 1.0
        (x0, y0), (x1, _) = inv.transform([[bb.x0, bb.y0], [bb.x0 + (bb.x1 - bb.x0) * frac, bb.y1]])
        ax.add_line(Line2D([x0, x1], [y0 - 0.012, y0 - 0.012], color="black", lw=0.6,
                           transform=ax.transAxes, clip_on=False))


FOOT = ("Step-1 models (EMA weights), evaluated with conf 0.001 and NMS IoU 0.6. Throughput: model forward pass, 1× NVIDIA A30, "
        "fp16, batch 1. Params and GFLOPs include both backbones of the step-1 model.\nInference memory: peak allocated GPU memory, batch 1, fp16. Training memory: peak PyTorch-reserved memory per GPU during step-1 training (batch 16 across 2 GPUs).\nTest: 6 held-out CryoPPP datasets ({n} micrographs); "
        "dataset 18jam15a excluded for all configurations (all scored ≈0 mAP@0.5; labels suspect). 95% CI: micrograph bootstrap stratified "
        "by dataset, n = 2,000.\nUnderlined: best value in each column. YOLOv7-D6 not included.")


def add_memory(tab):
    """Inference: peak allocated GPU memory in bench_backbone.py (batch 1, fp16, native size).
    Training: peak of the per-epoch GPU memory logged in results.txt (step 1, batch 16 over 2 GPUs = 8/GPU, native size)."""
    tab["Infer mem"] = [json.load(open(RESULTS / f"{c}_bench.json"))["peak_mem_GB"] for c in ORDER]
    tab["Train mem"] = [max(float(l.split()[1].rstrip("G")) for l in open(run_dir(c) / "results.txt")) for c in ORDER]
    return tab


C_TR, C_VA, C_TE = "#9ecae1", "#3182bd", "#de2d26"  # same colours as the bar panel


def draw_schematic(ax):
    """Split design: val = unseen micrographs from the training datasets; test = entirely new datasets."""
    from matplotlib.patches import FancyBboxPatch, Rectangle
    ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.set_axis_off()
    s, g = 0.38, 0.08  # micrograph square size, gap
    # training datasets box
    ax.add_patch(FancyBboxPatch((0.2, 2.6), 5.6, 6.3, boxstyle="round,pad=0.05,rounding_size=0.25",
                                fc="none", ec="#555555", lw=0.9))
    ax.text(3.0, 9.25, "Training datasets", ha="center", va="center", fontsize=10, fontweight="bold")
    rows = ["Dataset 1", "Dataset 2", "Dataset 3", "⋮", "Dataset N"]
    for i, name in enumerate(rows):
        y = 8.1 - i * 1.15
        ax.text(0.45, y + s / 2, name, ha="left", va="center", fontsize=8)
        if name == "⋮":  # font lacks U+22EE: draw three dots
            for d in range(3):
                ax.plot(0.75, y + 0.55 - d * 0.28, "o", ms=2, color="black")
            ax.texts[-1].remove()
            continue
        rng = np.random.default_rng(i + 3)
        val_idx = set(rng.choice(8, size=2, replace=False))  # ~20% random micrographs -> validation
        for k in range(8):
            ax.add_patch(Rectangle((1.85 + k * (s + g), y), s, s, fc=C_VA if k in val_idx else C_TR,
                                   ec="white", lw=0.6))
    ax.text(3.0, 2.95, "random micrograph split within each dataset", ha="center", va="center",
            fontsize=7.5, style="italic", color="#444444")
    # test box
    ax.add_patch(FancyBboxPatch((6.5, 4.9), 3.3, 4.0, boxstyle="round,pad=0.05,rounding_size=0.25",
                                fc="none", ec="#555555", lw=0.9, ls=(0, (3, 2))))
    ax.text(8.15, 9.25, "Held-out datasets", ha="center", va="center", fontsize=10, fontweight="bold")
    for i in range(3):
        y = 8.1 - i * 1.15
        for k in range(5):
            ax.add_patch(Rectangle((6.85 + k * (s + g), y), s, s, fc=C_TE, ec="white", lw=0.6))
    ax.text(8.15, 5.3, "never seen in training", ha="center", va="center", fontsize=7.5, style="italic",
            color="#444444")
    # legend
    for j, (c, t) in enumerate(((C_TR, "Train (6,224 micrographs)"), (C_VA, "Validation (1,563)"),
                                (C_TE, "Test (6 CryoPPP datasets, 1,584)"))):
        y = 1.75 - j * 0.62
        ax.add_patch(Rectangle((0.3, y), s, s, fc=c, ec="none"))
        ax.text(0.95, y + s / 2, t, ha="left", va="center", fontsize=8)
    # what each gap measures
    ax.text(6.5, 3.85, "Train → Val gap:", ha="left", va="center", fontsize=8, fontweight="bold")
    ax.text(6.5, 3.35, "overfitting (same datasets)", ha="left", va="center", fontsize=8)
    ax.text(6.5, 2.55, "Val → Test gap:", ha="left", va="center", fontsize=8, fontweight="bold")
    ax.text(6.5, 2.05, "generalisation to new datasets", ha="left", va="center", fontsize=8)


def main():
    tab = compute_table() if (os.environ.get("RECOMPUTE") or not TABLE_CSV.exists()) else pd.read_csv(TABLE_CSV)
    tab = add_memory(tab)
    n = int(tab["n_test_micrographs"].iloc[0]) if "n_test_micrographs" in tab else 1584
    print(tab.round(3).to_string(index=False))
    curves = A.training_curves()

    col = dict(zip(ORDER, ["#4c72b0", "#55a868", "#c44e52", "#8172b2", "#ccb974"]))
    fig = plt.figure(figsize=(16, 9.0))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 0.62], width_ratios=[1.15, 1, 1], hspace=0.42, wspace=0.25)
    axs, ax0, ax1 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[0, 2])
    ax2 = fig.add_subplot(gs[1, :])
    draw_schematic(axs)
    axs.set_title("a", loc="left", fontweight="bold")

    for c in ORDER:
        d = curves[curves.cfg == c]
        ax0.plot(d.epoch.to_numpy(), d.mAP50.to_numpy(), color=col[c], lw=1.4, label=LABEL[c])
    ax0.set(xlabel="Epoch", ylabel="Validation mAP@0.5")
    ax0.set_title("b", loc="left", fontweight="bold")
    ax0.legend(frameon=False, fontsize=8)

    tr, va, te = tab["Train mAP50"].values, tab["Val mAP50"].values, tab["Test mAP50"].values
    lo, hi = tab["Test CI lo"].values, tab["Test CI hi"].values
    x = np.arange(len(ORDER)); bw = 0.26
    for k, (vals, nm, cc) in enumerate(((tr, "Train subset", "#9ecae1"), (va, "Validation", "#3182bd"),
                                        (te, "Test (held-out datasets)", "#de2d26"))):
        ax1.bar(x + (k - 1) * bw, vals, bw, label=nm, color=cc)
    ax1.errorbar(x + bw, te, yerr=[te - lo, hi - te], fmt="none", ecolor="k", capsize=2, lw=0.8)
    ax1.set_xticks(x, [LABEL[c].replace("YOLOv7-", "") for c in ORDER])
    ax1.set(ylabel="mAP@0.5", ylim=(0, 1))
    ax1.set_title("c", loc="left", fontweight="bold")
    ax1.legend(frameon=False, fontsize=8, loc="upper right")
    for a in (ax0, ax1):
        a.spines[["top", "right"]].set_visible(False)

    ax2.set_title("d", loc="left", fontweight="bold")
    draw_table(fig, ax2, tab)
    # footnote moved to the figure legend (manuscript text)
    # ax2.text(0, -0.08, FOOT.format(n=f"{n:,}"), transform=ax2.transAxes, fontsize=7.5, va="top", color="#333333")
    for ext in ("png", "pdf"):
        fig.savefig(RESULTS / f"fig_backbone.{ext}", dpi=300, bbox_inches="tight")

    # standalone Supplementary Table 3, same style
    ft = plt.figure(figsize=(13.5, 3.5))
    at = ft.add_axes([0.02, 0.32, 0.96, 0.64])
    draw_table(ft, at, tab)
    at.text(0, -0.1, FOOT.format(n=f"{n:,}"), transform=at.transAxes, fontsize=7.5, va="top", color="#333333")
    for ext in ("png", "pdf"):
        ft.savefig(RESULTS / f"supp_table3.{ext}", dpi=300, bbox_inches="tight")
    print("wrote", RESULTS / "fig_backbone.png", RESULTS / "supp_table3.pdf")


if __name__ == "__main__":
    main()
