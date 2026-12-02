#!/usr/bin/env python3
"""Picker x denoiser F1 grid from results/pick_scores.csv (fig 6).

One cell per picker and denoiser. Each cell shows F1, precision/recall, and picks per reference
particle. GPU/CPU replicates are averaged, as in plot_pick_scores.py. Missing runs are drawn empty.
Writes PDF and SVG under results/figures/.

    python3 scripts/plot_picker_denoiser_grid.py
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from plot_timings import save, style


PICKERS = [("partinet", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz")]
DENOISERS = [
    ("raw", "None (raw)"),
    ("partinet", "PartiNet"),
    ("janni_pre", "JANNI\npretrained"),
    ("janni_tr", "JANNI\ntrained"),
    ("topaz_pre", "Topaz\npretrained"),
    ("topaz_tr", "Topaz\ntrained"),
    ("cryosparc", "CryoSPARC"),
]
# (picker, denoiser) -> run names in pick_scores.csv after stripping _gpuN/_cpuN, first present wins.
# exp7 runs (J99 micrographs) come before the older exp2/3/5 runs of the same combination.
RUNS = {
    ("partinet", "raw"): ["partinet_raw"],
    ("partinet", "partinet"): ["partinet_denoise_j99", "partinet_denoise"],
    ("partinet", "janni_pre"): ["partinet_janni_pretrained"],
    ("partinet", "janni_tr"): ["partinet_janni"],
    ("partinet", "topaz_pre"): ["partinet_topaz_pretrained"],
    ("partinet", "topaz_tr"): ["partinet_topaz_trained"],
    ("partinet", "cryosparc"): ["partinet_cryosparc_j125", "partinet_cryosparc"],
    ("cryolo", "raw"): ["cryolo_raw"],
    ("cryolo", "partinet"): ["cryolo_partinet"],
    ("cryolo", "janni_pre"): ["cryolo_pretrained_denoise"],
    ("cryolo", "janni_tr"): ["cryolo_trained_denoise"],
    ("cryolo", "topaz_pre"): ["cryolo_topaz_pretrained"],
    ("cryolo", "topaz_tr"): ["cryolo_topaz_trained"],
    ("cryolo", "cryosparc"): ["cryolo_cryosparc"],
    ("topaz", "raw"): ["topaz_raw"],
    ("topaz", "partinet"): ["topaz_partinet"],
    ("topaz", "janni_pre"): ["topaz_janni_pretrained"],
    ("topaz", "janni_tr"): ["topaz_janni_trained"],
    ("topaz", "topaz_pre"): ["topaz_topaz_pretrained", "topaz_pretrained_denoise"],
    ("topaz", "topaz_tr"): ["topaz_topaz_trained"],
    ("topaz", "cryosparc"): ["topaz_cryosparc"],
}
# Combinations scored on the original J2 micrographs; everything else used the J99 re-motion correction.
# Old "trained Topaz" rows (partinet_topaz, topaz_trained_denoise) are not mapped: Topaz 0.3.11 ignored the
# trained checkpoint, so they are pretrained-unet results.
J2_RUNS = {
    "partinet_raw", "partinet_denoise", "partinet_janni", "partinet_topaz", "partinet_cryosparc",
    "cryolo_raw", "topaz_raw", "topaz_pretrained_denoise", "topaz_trained_denoise",
}
REPLICATE_RE = re.compile(r"_(gpu|cpu)\d+$")
INK = "#333333"
MUTED = "#8a8a8a"
# Single-hue sequential ramp (light -> dark teal), F1 0 -> 0.5.
CMAP = LinearSegmentedColormap.from_list("f1", ["#eef6f4", "#9fd3c7", "#3c9a8a", "#0f5a4f"])
F1_MAX = 0.5


def load_runs(path: Path) -> dict[str, dict]:
    groups: dict[str, list[dict]] = {}
    with path.open(newline="") as f:
        for rec in csv.DictReader(f):
            if rec["run"] == "partinet_raw_gpu4_eman_png" or not rec.get("f1"):
                continue
            groups.setdefault(REPLICATE_RE.sub("", rec["run"]), []).append(rec)
    runs = {}
    for key, recs in groups.items():
        runs[key] = {
            "precision": np.mean([float(r["precision"]) for r in recs]),
            "recall": np.mean([float(r["recall"]) for r in recs]),
            "f1": np.mean([float(r["f1"]) for r in recs]),
            "pick_ratio": np.mean([float(r["n_pred"]) for r in recs]) / float(recs[0]["n_ref"]),
        }
    return runs


def plot_grid(runs: dict[str, dict], outdir: Path) -> list[str]:
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    missing = []
    for i, (picker, picker_label) in enumerate(PICKERS):
        for j, (denoiser, _) in enumerate(DENOISERS):
            name = next((n for n in RUNS[(picker, denoiser)] if n in runs), None)
            if name is None:
                missing.append(f"{picker_label} + {DENOISERS[j][1].replace(chr(10), ' ')}")
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor="white", edgecolor="#d0d0d0",
                                           hatch="////", linewidth=0.6))
                ax.text(j, i, "not run", ha="center", va="center", fontsize=6.5, color=MUTED)
                continue
            r = runs[name]
            shade = min(r["f1"] / F1_MAX, 1.0)
            ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor=CMAP(shade),
                                       edgecolor="white", linewidth=2))
            ink = "white" if shade > 0.6 else INK
            mark = "" if name in J2_RUNS else "*"
            ax.text(j, i - 0.14, f"{r['f1']:.2f}{mark}", ha="center", va="center", fontsize=9,
                    fontweight="bold", color=ink)
            ax.text(j, i + 0.2, f"P {r['precision']:.2f} · R {r['recall']:.2f}\n{r['pick_ratio']:.2g}× picks",
                    ha="center", va="center", fontsize=5.6, color=ink, linespacing=1.2)
    ax.set_xlim(-0.5, len(DENOISERS) - 0.5)
    ax.set_ylim(len(PICKERS) - 0.5, -0.5)
    ax.set_xticks(range(len(DENOISERS)))
    ax.set_xticklabels([label for _, label in DENOISERS], fontsize=7)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(PICKERS)))
    ax.set_yticklabels([label for _, label in PICKERS], fontsize=8)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_ylabel("Picker")
    ax.set_xlabel("Denoiser", labelpad=6)
    ax.xaxis.set_label_position("top")

    sm = plt.cm.ScalarMappable(cmap=CMAP, norm=plt.Normalize(0, F1_MAX))
    cbar = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.02)
    cbar.set_label("F1", fontsize=7)
    cbar.ax.tick_params(labelsize=7)
    cbar.outline.set_visible(False)

    fig.suptitle("Picker × denoiser accuracy — EMPIAR-10676 (136,064 reference particles)", y=1.14)
    fig.text(
        0.0,
        -0.06,
        "Cell: F1 (bold), precision and recall, picks per reference particle. "
        "* scored on re-motion-corrected micrographs (CryoSPARC J99); others on the original J2 micrographs. "
        "crYOLO on denoised input uses the general model for denoised micrographs (no filter). "
        "Trained Topaz loads the retrained checkpoint via topaz_denoise_path.py. "
        "CryoSPARC-denoised coordinates are rescaled from the binned denoiser output.",
        fontsize=6.5,
        wrap=True,
    )
    save(fig, outdir, "fig6_picker_denoiser_grid")
    return missing


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=str(root / "results" / "pick_scores.csv"))
    parser.add_argument("--outdir", default=str(root / "results" / "figures"))
    args = parser.parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    style()
    missing = plot_grid(load_runs(Path(args.csv)), outdir)
    if missing:
        print("not run yet: " + "; ".join(missing))


if __name__ == "__main__":
    main()
