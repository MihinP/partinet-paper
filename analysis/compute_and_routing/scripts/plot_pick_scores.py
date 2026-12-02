#!/usr/bin/env python3
"""Pick-quality figure from results/pick_scores.csv.

Collapses GPU/CPU replicates (pick quality does not depend on compute) to one
point per picker x denoiser, then plots precision vs recall with iso-F1 curves
and the number of picks per reference particle. Writes PDF and SVG under
results/figures/. Re-run after score_picks.py.

    python3 scripts/plot_pick_scores.py
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from plot_timings import COLORS, LABELS, save, style


# run name with _gpuN/_cpuN stripped -> (picker, external denoiser or None)
PIPELINES = {
    "partinet_raw": ("partinet", None),
    "cryolo_raw": ("cryolo", None),
    "topaz_raw": ("topaz", None),
    "cryosegnet": ("cryosegnet", None),
    "cryotransformer": ("cryotransformer", None),
    "partinet_denoise": ("partinet", "PartiNet"),
    "partinet_cryosparc": ("partinet", "CryoSPARC"),
    "partinet_janni": ("partinet", "JANNI"),
    "partinet_topaz": ("partinet", "Topaz pretrained"),
    "topaz_pretrained_denoise": ("topaz", "Topaz pretrained"),
    "cryolo_pretrained_denoise": ("cryolo", "JANNI pretrained"),
    "cryolo_trained_denoise": ("cryolo", "JANNI trained"),
}
# PNG input is a format check of the raw PartiNet run. topaz_trained_denoise is the pretrained unet again
# (Topaz 0.3.11 ignored the -m checkpoint), so it duplicates topaz_pretrained_denoise.
EXCLUDED = {"partinet_raw_gpu4_eman_png", "topaz_trained_denoise"}
# exp7 picker x denoiser runs are plotted in fig 6 (plot_picker_denoiser_grid.py), not here.
EXP7_RUNS = {
    "topaz_janni_pretrained", "topaz_janni_trained", "topaz_partinet", "topaz_topaz_pretrained",
    "topaz_topaz_trained", "topaz_cryosparc", "cryolo_partinet", "cryolo_topaz_pretrained",
    "cryolo_topaz_trained", "cryolo_cryosparc", "partinet_janni_pretrained", "partinet_topaz_pretrained",
    "partinet_topaz_trained", "partinet_cryosparc_j125",
}
REPLICATE_RE = re.compile(r"_(gpu|cpu)\d+$")
INK = "#333333"
P_TOP = 0.5  # top of the precision axis in plot_pr (fig5a raises it)
ARROW_PICKERS = ("partinet",)  # pickers whose raw point gets arrows to its denoised runs (fig5a adds more)
MUTED = "#8a8a8a"

# Label text, offset (points) and alignment per pipeline in the PR panel; None = no label.
# A fourth element True draws a leader line from the label to its point.
PR_LABELS = {
    "partinet_raw": ("PartiNet (raw)", (7, -3), "left"),
    "partinet_denoise": ("PartiNet + PartiNet denoise", (7, 3), "left"),
    "partinet_cryosparc": ("PartiNet + CryoSPARC denoise", (-4, -10), "center"),
    "partinet_janni": ("PartiNet + JANNI", (7, -3), "left"),
    "partinet_topaz": ("PartiNet + Topaz (pretrained)", (7, 2), "left"),
    "cryosegnet": ("CryoSegNet", (7, -3), "left"),
    "cryolo_raw": ("crYOLO", (-7, 6), "right"),
    "cryotransformer": ("CryoTransformer", (-7, -2), "right"),
    "topaz_raw": ("Topaz", (-7, -2), "right"),
    "topaz_pretrained_denoise": ("Topaz + Topaz denoise\n(pretrained)", (-7, -4), "right"),
    "cryolo_pretrained_denoise": ("crYOLO + JANNI\n(pretrained)", (-29, -46), "center", True),
    "cryolo_trained_denoise": ("crYOLO + JANNI (trained)", (0, -10), "center"),
}


def load_pipelines(path: Path) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    with path.open(newline="") as f:
        for rec in csv.DictReader(f):
            if rec["run"] in EXCLUDED:
                continue
            key = REPLICATE_RE.sub("", rec["run"])
            if key in EXP7_RUNS:
                continue
            if key not in PIPELINES:
                raise SystemExit(f"unmapped run in pick_scores.csv: {rec['run']}")
            groups.setdefault(key, []).append(rec)

    pipelines = []
    for key, recs in groups.items():
        method, denoiser = PIPELINES[key]
        f1 = [float(r["f1"]) for r in recs]
        n_pred = np.mean([float(r["n_pred"]) for r in recs])
        n_ref = float(recs[0]["n_ref"])
        pipelines.append(
            {
                "key": key,
                "method": method,
                "denoiser": denoiser,
                "n_runs": len(recs),
                "precision": np.mean([float(r["precision"]) for r in recs]),
                "recall": np.mean([float(r["recall"]) for r in recs]),
                "f1": float(np.mean(f1)),
                "f1_spread": max(f1) - min(f1),
                "pick_ratio": n_pred / n_ref,
            }
        )
    return pipelines


def describe(p: dict) -> str:
    name = LABELS[p["method"]]
    if not p["denoiser"]:
        return name
    denoiser, _, variant = p["denoiser"].partition(" ")
    suffix = f" ({variant})" if variant else ""
    return f"{name} + {denoiser} denoise{suffix}"


def draw_iso_f1(ax: plt.Axes) -> None:
    for f in (0.2, 0.3, 0.4, 0.5):
        r = np.linspace(f / (2 - f) + 1e-4, 1.0, 200)
        p = f * r / (2 * r - f)
        keep = p <= P_TOP + 0.02
        ax.plot(r[keep], p[keep], color="#c8c8c8", lw=0.7, ls="--", zorder=0)
        # label where the curve meets the top of the axes (precision = P_TOP)
        r_top = f * P_TOP / (2 * P_TOP - f)
        ax.text(r_top, P_TOP + 0.005, f"{f:.1f}", fontsize=6.5, color=MUTED, va="bottom", ha="center")
    ax.text(0.03, P_TOP + 0.005, "F1", fontsize=6.5, color=MUTED, va="bottom", ha="center")


def plot_pr(ax: plt.Axes, pipelines: list[dict]) -> None:
    draw_iso_f1(ax)
    by_key = {p["key"]: p for p in pipelines}

    for method in ARROW_PICKERS:
        raw = by_key.get(f"{method}_raw")
        if raw is None:
            continue
        for p in pipelines:
            if p["method"] == method and p["denoiser"]:
                ax.annotate(
                    "",
                    xy=(p["recall"], p["precision"]),
                    xytext=(raw["recall"], raw["precision"]),
                    arrowprops=dict(
                        arrowstyle="-|>",
                        color=COLORS[method],
                        alpha=0.35,
                        lw=0.9,
                        shrinkA=5,
                        shrinkB=5,
                        mutation_scale=7,
                    ),
                    zorder=1,
                )

    for p in pipelines:
        color = COLORS[p["method"]]
        hollow = p["denoiser"] is not None
        ax.scatter(
            p["recall"],
            p["precision"],
            s=42,
            marker="o",
            facecolor="white" if hollow else color,
            edgecolor=color,
            linewidth=1.6 if hollow else 1.0,
            zorder=3,
        )
        label = PR_LABELS.get(p["key"])
        if label:
            text, offset, ha = label[:3]
            leader = len(label) > 3 and label[3]
            ax.annotate(
                text,
                (p["recall"], p["precision"]),
                xytext=offset,
                textcoords="offset points",
                ha=ha,
                va="center",
                fontsize=6.5,
                color=INK,
                zorder=4,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6, shrinkA=2, shrinkB=5) if leader else None,
            )

    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, P_TOP)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("A  Precision vs recall", loc="left", pad=14)
    ax.scatter([], [], s=42, color=MUTED, label="Raw micrographs")
    ax.scatter([], [], s=42, facecolor="white", edgecolor=MUTED, linewidth=1.6, label="External denoiser")
    ax.legend(loc="lower left", frameon=False, handletextpad=0.2)


def plot_ratio(ax: plt.Axes, pipelines: list[dict]) -> None:
    rows = sorted(pipelines, key=lambda p: p["pick_ratio"])
    y = np.arange(len(rows))
    for i, p in enumerate(rows):
        color = COLORS[p["method"]]
        hollow = p["denoiser"] is not None
        ax.barh(
            i,
            p["pick_ratio"],
            height=0.62,
            color="white" if hollow else color,
            edgecolor=color,
            linewidth=1.2 if hollow else 0,
        )
        ax.text(
            p["pick_ratio"] * 1.08,
            i,
            f"{p['pick_ratio']:.2f}×" if p["pick_ratio"] < 1 else f"{p['pick_ratio']:.1f}×",
            va="center",
            fontsize=6.5,
            color=INK,
        )
    ax.axvline(1.0, color=INK, lw=0.8, ls=":")
    ax.text(1.0, len(rows) - 0.3, " 1× = reference count", fontsize=6.5, color=MUTED, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(0.1, 30)
    ticks = [0.1, 0.3, 1, 3, 10, 30]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t:g}×" for t in ticks])
    ax.minorticks_off()
    ax.set_ylim(-0.6, len(rows) + 0.2)
    ax.set_yticks(y)
    ax.set_yticklabels([describe(p) for p in rows], fontsize=7)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Picks per reference particle")
    ax.set_title("B  Picks per reference particle", loc="left", pad=14)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=str(root / "results" / "pick_scores.csv"))
    parser.add_argument("--outdir", default=str(root / "results" / "figures"))
    args = parser.parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    pipelines = load_pipelines(Path(args.csv))
    for p in sorted(pipelines, key=lambda p: -p["f1"]):
        print(
            f"{p['key']:<26} n={p['n_runs']}  P={p['precision']:.3f}  R={p['recall']:.3f}  "
            f"F1={p['f1']:.3f} (spread {p['f1_spread']:.4f})  picks/ref={p['pick_ratio']:.2f}"
        )

    style()
    fig, axes = plt.subplots(
        1, 2, figsize=(7.2, 3.4), gridspec_kw={"width_ratios": [1.35, 1], "wspace": 1.0}
    )
    plot_pr(axes[0], pipelines)
    plot_ratio(axes[1], pipelines)
    fig.suptitle("Particle picking accuracy — EMPIAR-10676 (n = 2307 micrographs, 136,064 reference particles)", y=1.03)
    fig.text(
        0.0,
        -0.17,
        "True positive: one-to-one match within 250 px of a reference particle. "
        "GPU/CPU replicates of the same pipeline are averaged (F1 differs by < 0.002). "
        "CryoTransformer and CryoSegNet denoise inside detection and are shown as raw-input pickers. "
        "crYOLO + JANNI was rerun on re-motion-corrected micrographs after a float16 overflow fix. "
        "Topaz denoising here is the pretrained unet (trained checkpoint ignored by Topaz 0.3.11; see fig 6). "
        "Not shown: PartiNet on PNG input (same as raw).",
        fontsize=7,
        wrap=True,
    )
    save(fig, outdir, "fig5_pick_scores")


if __name__ == "__main__":
    main()
