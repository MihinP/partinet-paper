#!/usr/bin/env python3
"""Standalone, larger versions of the precision-vs-recall panels:
  fig5 panel A (all pickers, results/pick_scores.csv)       -> fig5a_precision_recall.{pdf,svg}
  fig6 panel A (exp6 PartiNet threshold sweep)              -> fig6a_precision_recall.{pdf,svg}
Drawing is reused from plot_pick_scores.plot_pr and plot_exp6_pr.plot_pr; only the canvas grows.

    python3 scripts/plot_pr_panels.py [--outdir DIR] [--size W H]
"""
from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import plot_exp6_pr  # noqa: E402
import plot_pick_scores  # noqa: E402
from plot_timings import save, style  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# The high-recall cluster (crYOLO, CryoTransformer, Topaz, ...) collides at fig5 size; on the
# larger canvas fan those labels out with leaders. Other labels keep fig5's placement.
FIG5A_LABELS = {
    "partinet_raw": ("PartiNet (raw)", (0, 13), "center"),
    "cryolo_raw": ("crYOLO", (-58, 10), "right", True),
    "cryotransformer": ("CryoTransformer", (-52, -12), "right", True),
    "partinet_cryosparc": ("PartiNet + CryoSPARC denoise", (2, 14), "right"),
    "partinet_janni": ("PartiNet + JANNI", (0, -12), "center"),
    "cryolo_pretrained_denoise": ("crYOLO + JANNI\n(pretrained)", (-72, -42), "right", True),
    "topaz_raw": ("Topaz", (-40, 0), "right", True),
    # all six Topaz + denoiser runs sit at recall 0.94-1.00, precision 0.08-0.10: one shared label
    "topaz_pretrained_denoise": ("Topaz + any external denoiser\n(PartiNet, JANNI, Topaz, CryoSPARC)", (-40, -32), "center", True),
    "cryolo_partinet": ("crYOLO + PartiNet denoise", (8, 0), "left"),
    "cryolo_topaz_pretrained": ("crYOLO + Topaz (pretrained)", (7, -2), "left"),
    "cryolo_topaz_trained": ("crYOLO + Topaz (trained)", (7, 0), "left"),
    "cryolo_cryosparc": ("crYOLO + CryoSPARC denoise", (-7, 0), "right"),
}


# fig6a: with the larger text the low-recall cluster (t = 0.30-0.90) needs more room.
FIG6A_LABELS = {
    0.30: ((10, 14), "left"),
    0.50: ((30, -34), "left"),
    0.70: ((12, -52), "left"),
    0.90: ((4, 11), "left"),
}


FIG5A_TEXT_SCALE = 1.45  # fig5a and fig6a: every text element (labels, ticks, legend, title, footnote)


def footnote(fig: plt.Figure, text: str, width: int = 110) -> None:
    fig.text(0.0, -0.02, textwrap.fill(text, width), fontsize=7, va="top")


def scale_text(fig: plt.Figure, factor: float) -> None:
    for t in fig.findobj(matplotlib.text.Text):
        t.set_fontsize(t.get_fontsize() * factor)


# fig5a data (2026-11-16): same pipelines and design as before, values from the y-flip-corrected 250 px
# scores (results/pick_scores.csv), except the points the user asked to keep from the earlier scoring
# (results/pick_scores_unflipped_20261116.csv): PartiNet raw, and CryoTransformer / CryoSegNet until their
# venv reruns are scored. Composed rows go to results/pick_scores_fig5a.csv under the old pipeline names.
FIG5A_NEW = {  # fig5a pipeline -> run in pick_scores.csv
    "cryolo_raw": "cryolo_raw",
    "topaz_raw": "topaz_raw",
    "partinet_denoise": "partinet_denoise_j99",
    "partinet_cryosparc": "partinet_cryosparc_j125_gpu4",
    "partinet_janni": "partinet_janni_trained_gpu4",
    "partinet_topaz": "partinet_topaz_pretrained_gpu4",
    "topaz_pretrained_denoise": "topaz_topaz_pretrained",
    "cryolo_pretrained_denoise": "cryolo_pretrained_denoise",
    "cryolo_trained_denoise": "cryolo_trained_denoise",
    # exp7: crYOLO and Topaz on the other denoisers (J99 micrographs)
    "cryolo_partinet": "cryolo_partinet",
    "cryolo_topaz_pretrained": "cryolo_topaz_pretrained",
    "cryolo_topaz_trained": "cryolo_topaz_trained",
    "cryolo_cryosparc": "cryolo_cryosparc",
    "topaz_partinet": "topaz_partinet",
    "topaz_janni_pretrained": "topaz_janni_pretrained",
    "topaz_janni_trained": "topaz_janni_trained",
    "topaz_topaz_trained": "topaz_topaz_trained",
    "topaz_cryosparc": "topaz_cryosparc",
}
FIG5A_PIPELINES = {  # exp7 runs: plot_pick_scores skips them (fig 6), fig5a plots them
    "cryolo_partinet": ("cryolo", "PartiNet"),
    "cryolo_topaz_pretrained": ("cryolo", "Topaz pretrained"),
    "cryolo_topaz_trained": ("cryolo", "Topaz trained"),
    "cryolo_cryosparc": ("cryolo", "CryoSPARC"),
    "topaz_partinet": ("topaz", "PartiNet"),
    "topaz_janni_pretrained": ("topaz", "JANNI pretrained"),
    "topaz_janni_trained": ("topaz", "JANNI trained"),
    "topaz_topaz_trained": ("topaz", "Topaz trained"),
    "topaz_cryosparc": ("topaz", "CryoSPARC"),
}
FIG5A_KEPT = ["partinet_raw", "cryotransformer", "cryosegnet"]  # all replicates, averaged as before
FIG5A_P_TOP = 0.55


def fig5a_csv() -> Path:
    import csv
    import re

    def read(path: Path) -> list[dict]:
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    new = {r["run"]: r for r in read(ROOT / "results" / "pick_scores.csv")}
    old = read(ROOT / "results" / "pick_scores_unflipped_20261116.csv")
    rows = []
    for key, run in FIG5A_NEW.items():
        if run not in new:
            raise SystemExit(f"fig5a: {run} not in pick_scores.csv")
        rows.append({**new[run], "run": key, "source_run": run, "source": "pick_scores.csv"})
    rep = re.compile(r"_(gpu|cpu)\d+$")
    for key in FIG5A_KEPT:
        recs = [r for r in old if rep.sub("", r["run"]) == key]
        if not recs:
            raise SystemExit(f"fig5a: {key} not in pick_scores_unflipped_20261116.csv")
        rows += [{**r, "source_run": r["run"], "source": "pick_scores_unflipped_20261116.csv"} for r in recs]
    out = ROOT / "results" / "pick_scores_fig5a.csv"
    fields = list(rows[0].keys())
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return out


def fig5a(outdir: Path, size: tuple[float, float]) -> None:
    saved_pipes, saved_exp7 = dict(plot_pick_scores.PIPELINES), set(plot_pick_scores.EXP7_RUNS)
    plot_pick_scores.PIPELINES.update(FIG5A_PIPELINES)
    plot_pick_scores.EXP7_RUNS.clear()
    try:
        pipelines = plot_pick_scores.load_pipelines(fig5a_csv())
    finally:
        plot_pick_scores.PIPELINES.clear()
        plot_pick_scores.PIPELINES.update(saved_pipes)
        plot_pick_scores.EXP7_RUNS.update(saved_exp7)
    for p in sorted(pipelines, key=lambda p: -p["f1"]):
        print(f"fig5a {p['key']:<26} P={p['precision']:.3f} R={p['recall']:.3f} F1={p['f1']:.3f}")
    fig, ax = plt.subplots(figsize=size)
    saved = dict(plot_pick_scores.PR_LABELS)
    plot_pick_scores.PR_LABELS.update(FIG5A_LABELS)
    plot_pick_scores.P_TOP = FIG5A_P_TOP
    plot_pick_scores.ARROW_PICKERS = ("partinet", "cryolo", "topaz")
    try:
        plot_pick_scores.plot_pr(ax, pipelines)
    finally:
        plot_pick_scores.PR_LABELS.clear()
        plot_pick_scores.PR_LABELS.update(saved)
        plot_pick_scores.P_TOP = 0.5
        plot_pick_scores.ARROW_PICKERS = ("partinet",)
    ax.set_title("Precision vs recall — EMPIAR-10676\n(2307 micrographs, 136,064 reference particles)",
                 loc="left", pad=16)
    footnote(fig, "True positive: one-to-one match within 250 px of a reference particle. Dashed: iso-F1. "
                  "Arrows: each picker on raw micrographs → the same picker on externally denoised micrographs. GPU/CPU replicates "
                  "are averaged. CryoTransformer and CryoSegNet denoise inside detection and are shown as "
                  "raw-input pickers. Scores use the corrected reference orientation (2026-11-16) on "
                  "re-motion-corrected micrographs; PartiNet (raw), CryoTransformer and CryoSegNet are from "
                  "the earlier scoring run.", width=82)
    scale_text(fig, FIG5A_TEXT_SCALE)
    save(fig, outdir, "fig5a_precision_recall")


def fig6a(outdir: Path, size: tuple[float, float]) -> None:
    rows = plot_exp6_pr.load(ROOT / "results" / "exp6_conf_scores.csv")
    fig, ax = plt.subplots(figsize=size)
    saved = dict(plot_exp6_pr.PR_LABELS)
    plot_exp6_pr.PR_LABELS.update(FIG6A_LABELS)
    try:
        plot_exp6_pr.plot_pr(ax, rows)
    finally:
        plot_exp6_pr.PR_LABELS.clear()
        plot_exp6_pr.PR_LABELS.update(saved)
    ax.set_title("PartiNet confidence threshold sweep — precision vs recall\n(EMPIAR-10676, PartiNet-denoised)",
                 loc="left", pad=16)
    footnote(fig, "One PartiNet detection at confidence 0, thresholded with partinet star (keeps conf > t) in "
                  "steps of 0.05. True positive: one-to-one match within 250 px of a reference particle. "
                  "Dashed: iso-F1. Filled: thresholds sent to CryoSPARC 2D classification.", width=82)
    scale_text(fig, FIG5A_TEXT_SCALE)
    save(fig, outdir, "fig6a_precision_recall")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", default=str(ROOT / "results" / "figures"))
    parser.add_argument("--size", nargs=2, type=float, default=(7.0, 5.6))
    args = parser.parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    style()
    fig5a(outdir, tuple(args.size))
    fig6a(outdir, tuple(args.size))


if __name__ == "__main__":
    main()
