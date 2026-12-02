#!/usr/bin/env python3
"""Publication figures from results/timings.csv.

Writes PDF and SVG under results/figures/. Re-run after summarize_timings.py.

    python3 scripts/plot_timings.py
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch


METHODS = ("partinet", "cryolo", "topaz")
GPU_METHODS = ("partinet", "cryolo", "topaz", "cryotransformer", "cryosegnet")
INTEGRATED = ("cryotransformer", "cryosegnet")
LABELS = {
    "partinet": "PartiNet",
    "cryolo": "crYOLO",
    "topaz": "Topaz",
    "cryotransformer": "CryoTransformer",
    "cryosegnet": "CryoSegNet",
}
# picker colours (user-specified, 2026-11-13)
COLORS = {
    "partinet": "#FD7901",  # orange
    "cryolo": "#0E7175",  # teal
    "topaz": "#C35BCA",  # purple
    "cryotransformer": "#6FA8DC",  # light blue
    "cryosegnet": "#555555",  # dark grey
}
MARKERS = {
    "partinet": "o",
    "cryolo": "o",
    "topaz": "D",
    "cryotransformer": "s",
    "cryosegnet": "^",
}
STAGE_COLORS = {
    "train": "#4d4d4d",
    "denoise": "#80b1d3",
    "detect": "#fdb462",
    "integrated": "#e6ab02",
}


def parse_bool(val: str) -> bool:
    return str(val).strip().lower() in {"true", "1", "yes"}


def load_csv(path: Path) -> list[dict]:
    rows = []
    with path.open(newline="") as f:
        for rec in csv.DictReader(f):
            rec["ok"] = parse_bool(rec.get("ok") or "")
            for key in ("gpus", "cpus", "n_micrographs"):
                rec[key] = int(float(rec[key])) if rec.get(key) else 0
            for key in (
                "wall_seconds",
                "micrographs_per_second",
                "partinet_log_rate",
                "partinet_log_seconds",
            ):
                raw = rec.get(key) or ""
                rec[key] = float(raw) if raw else None
            rows.append(rec)
    return rows


def ok_detect(rows: list[dict], experiment: str, method: str) -> list[dict]:
    pts = [
        r
        for r in rows
        if r["ok"]
        and r.get("experiment") == experiment
        and r.get("method") == method
        and r.get("stage") == "detect"
        and r.get("wall_seconds")
    ]
    return pts


def style() -> None:
    plt.rcParams.update(
        {
            "font.size": 8,
            "axes.labelsize": 8,
            "axes.titlesize": 9,
            "legend.fontsize": 7,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.08,
        }
    )


def save(fig: plt.Figure, outdir: Path, name: str) -> None:
    for ext in ("pdf", "svg"):
        dest = outdir / f"{name}.{ext}"
        fig.savefig(dest)
        print(f"wrote {dest}")
    plt.close(fig)


def plot_gpu(rows: list[dict], outdir: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1))
    for method in GPU_METHODS:
        pts = sorted(ok_detect(rows, "exp1_raw_gpu", method), key=lambda r: r["gpus"])
        if not pts:
            continue
        xs = [r["gpus"] for r in pts]
        rate = [r["micrographs_per_second"] for r in pts]
        minutes = [r["wall_seconds"] / 60.0 for r in pts]
        marker = MARKERS[method]
        axes[0].plot(
            xs, rate, color=COLORS[method], marker=marker, label=LABELS[method], lw=1.4
        )
        axes[1].plot(
            xs, minutes, color=COLORS[method], marker=marker, label=LABELS[method], lw=1.4
        )
        if method == "partinet":
            log_rate = [r["partinet_log_rate"] for r in pts if r["partinet_log_rate"]]
            log_x = [r["gpus"] for r in pts if r["partinet_log_rate"]]
            if log_rate:
                axes[0].plot(
                    log_x,
                    log_rate,
                    color=COLORS[method],
                    ls="--",
                    marker="s",
                    ms=4,
                    label="PartiNet detect.log",
                )
    for ax, ylabel, title in zip(
        axes,
        ["Throughput (micrographs/s)", "Wall time (min)"],
        ["Throughput", "Wall time"],
    ):
        ax.set_yscale("log")
        ax.set_xlabel("GPUs")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.set_xticks([1, 2, 3, 4])
        ax.set_xlim(0.7, 4.3)
    axes[0].legend(loc="best", frameon=False)
    fig.suptitle("Experiment 1 — raw micrographs, GPU pick (n = 2484)", y=1.03)
    fig.text(
        0.0,
        -0.08,
        "Topaz, CryoTransformer, and CryoSegNet are 1 GPU only. "
        "Topaz wall time is preprocess + extract. "
        "CryoTransformer and CryoSegNet denoise inside detection. "
        "Dashed PartiNet series is the tool-reported detect.log rate (excludes startup).",
        fontsize=7,
        wrap=True,
    )
    save(fig, outdir, "fig1_gpu_scaling")


def plot_cpu(rows: list[dict], outdir: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1))
    plotted_topaz = False
    for method in METHODS:
        pts = sorted(ok_detect(rows, "exp4_raw_cpu", method), key=lambda r: r["cpus"])
        if not pts:
            continue
        if method == "topaz":
            plotted_topaz = True
        xs = [r["cpus"] for r in pts]
        rate = [r["micrographs_per_second"] for r in pts]
        minutes = [r["wall_seconds"] / 60.0 for r in pts]
        axes[0].plot(xs, rate, color=COLORS[method], marker="o", label=LABELS[method], lw=1.4)
        axes[1].plot(
            xs, minutes, color=COLORS[method], marker="o", label=LABELS[method], lw=1.4
        )
        if method == "partinet":
            log_rate = [r["partinet_log_rate"] for r in pts if r["partinet_log_rate"]]
            log_x = [r["cpus"] for r in pts if r["partinet_log_rate"]]
            if log_rate:
                axes[0].plot(
                    log_x,
                    log_rate,
                    color=COLORS[method],
                    ls="--",
                    marker="s",
                    ms=4,
                    label="PartiNet detect.log",
                )
    for ax, ylabel, title in zip(
        axes,
        ["Throughput (micrographs/s)", "Wall time (min)"],
        ["Throughput", "Wall time"],
    ):
        ax.set_yscale("log")
        ax.set_xlabel("CPUs")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.set_xticks([8, 16, 32, 64])
        ax.set_xlim(6, 70)
    axes[0].legend(loc="best", frameon=False)
    fig.suptitle("Experiment 4 — raw micrographs, CPU pick (n = 2484)", y=1.03)
    topaz_note = (
        "Topaz CPU included."
        if plotted_topaz
        else "Topaz CPU omitted (preprocess not finished; ok=False)."
    )
    fig.text(
        0.0,
        -0.08,
        topaz_note + " crYOLO does not scale; 64 CPUs is slower than 8–16.",
        fontsize=7,
        wrap=True,
    )
    save(fig, outdir, "fig2_cpu_scaling")


def stage_hours(rows: list[dict], experiment: str, method: str, stage: str) -> float | None:
    matches = [
        r
        for r in rows
        if r["ok"]
        and r.get("experiment") == experiment
        and r.get("method") == method
        and r.get("stage") == stage
        and r.get("wall_seconds")
    ]
    if not matches:
        return None
    return matches[-1]["wall_seconds"] / 3600.0


def pipeline_row(rows: list[dict], experiment: str, method: str, include_train: bool) -> dict:
    train = 0.0
    if include_train:
        even = stage_hours(rows, experiment, method, "even_odd")
        tr = stage_hours(rows, experiment, method, "train")
        train = (even or 0.0) + (tr or 0.0)
    denoise = stage_hours(rows, experiment, method, "denoise")
    detect = stage_hours(rows, experiment, method, "detect")
    incomplete = denoise is None or detect is None
    if include_train and method == "topaz" and train == 0:
        incomplete = True
    return {
        "method": method,
        "train": train if include_train else 0.0,
        "denoise": denoise or 0.0,
        "detect": detect or 0.0,
        "incomplete": incomplete,
        "has_train": include_train,
        "missing_denoise": denoise is None,
        "missing_detect": detect is None,
    }


def integrated_row(rows: list[dict], method: str) -> dict | None:
    """Exp1 detect time. Denoise is inside the picker, not a separate stage."""
    hours = stage_hours(rows, "exp1_raw_gpu", method, "detect")
    if hours is None:
        return None
    return {
        "method": method,
        "train": 0.0,
        "denoise": 0.0,
        "detect": 0.0,
        "integrated": hours,
        "incomplete": False,
        "has_train": False,
        "integrated_only": True,
    }


def plot_pipelines(rows: list[dict], outdir: Path) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.2), sharex=True)
    panels = [
        (
            axes[0],
            "Experiment 2 — pretrained denoise + pick",
            "exp2_pretrained_denoise",
            ["partinet", "cryolo", "topaz", "cryotransformer", "cryosegnet"],
            False,
        ),
        (
            axes[1],
            "Experiment 3 — trained denoise + pick (PartiNet skipped)",
            "exp3_trained_denoise",
            ["cryolo", "topaz"],
            True,
        ),
    ]
    for ax, title, exp, methods, include_train in panels:
        recs = []
        for method in methods:
            if method in INTEGRATED:
                rec = integrated_row(rows, method)
                if rec is not None:
                    recs.append(rec)
                continue
            recs.append(pipeline_row(rows, exp, method, include_train))
        y = list(range(len(recs)))
        ax.set_title(title)
        ax.set_yticks(y)
        labels = []
        for rec in recs:
            name = LABELS[rec["method"]]
            if rec.get("integrated_only"):
                name += " (integrated)"
            elif rec["incomplete"]:
                name += " (incomplete)"
            labels.append(name)
        ax.set_yticklabels(labels)
        ax.invert_yaxis()
        for i, rec in enumerate(recs):
            left = 0.0
            stages = []
            if rec.get("integrated_only"):
                stages.append(("integrated", rec["integrated"]))
            else:
                if rec["has_train"]:
                    stages.append(("train", rec["train"]))
                stages += [("denoise", rec["denoise"]), ("detect", rec["detect"])]
            for stage, width in stages:
                if width <= 0:
                    continue
                ax.barh(
                    i,
                    width,
                    left=left,
                    height=0.55,
                    color=STAGE_COLORS[stage],
                    edgecolor="white",
                    linewidth=0.4,
                )
                left += width
            if rec["incomplete"]:
                hatch_w = max(0.25, 0.12 * max(left, 1.0))
                ax.barh(
                    i,
                    hatch_w,
                    left=left,
                    height=0.55,
                    facecolor="white",
                    edgecolor=COLORS[rec["method"]],
                    hatch="///",
                    linewidth=0.8,
                    label="_nolegend_",
                )
                ax.text(
                    left + hatch_w + 0.05,
                    i,
                    "OOM / not finished",
                    va="center",
                    fontsize=6.5,
                    color=COLORS[rec["method"]],
                )
        ax.set_ylabel("")
    axes[1].set_xlabel("Wall time (h)")
    legend = [
        Patch(facecolor=STAGE_COLORS["train"], label="Train (incl. Topaz even/odd)"),
        Patch(facecolor=STAGE_COLORS["denoise"], label="Denoise"),
        Patch(facecolor=STAGE_COLORS["detect"], label="Detect"),
        Patch(
            facecolor=STAGE_COLORS["integrated"],
            label="Integrated denoise+detect",
        ),
        Patch(
            facecolor="white",
            edgecolor="#555555",
            hatch="///",
            label="Incomplete stage (not plotted as finished time)",
        ),
    ]
    axes[0].legend(handles=legend, loc="lower right", frameon=False)
    fig.text(
        0.0,
        -0.04,
        "crYOLO detect on JANNI-denoised micrographs found 0 particles at -t 0.01 "
        "(compute wall time is valid; picking is not). "
        "CryoTransformer and CryoSegNet denoise inside detection; the gold bar is the Exp1 pick time, not a second run. "
        "Hatched bars mark incomplete stages only (not drawn as finished time).",
        fontsize=7,
        wrap=True,
    )
    save(fig, outdir, "fig3_pipelines")


def plot_speedup(rows: list[dict], outdir: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1))

    # GPU: relative to 1 GPU
    ax = axes[0]
    gpus = [1, 2, 3, 4]
    ax.plot(gpus, gpus, color="#888888", ls=":", lw=1, label="Ideal linear")
    for method in ("partinet", "cryolo"):
        pts = {r["gpus"]: r["wall_seconds"] for r in ok_detect(rows, "exp1_raw_gpu", method)}
        if 1 not in pts:
            continue
        base = pts[1]
        xs = sorted(pts)
        ys = [base / pts[g] for g in xs]
        ax.plot(xs, ys, color=COLORS[method], marker="o", label=LABELS[method], lw=1.4)
    ax.set_xlabel("GPUs")
    ax.set_ylabel("Speedup vs 1 GPU")
    ax.set_title("GPU scaling efficiency")
    ax.set_xticks(gpus)
    ax.set_xlim(0.7, 4.3)
    ax.set_ylim(0, 4.5)
    ax.legend(loc="upper left", frameon=False)

    # CPU: relative to 8 CPUs; ideal is n/8
    ax = axes[1]
    cpus = [8, 16, 32, 64]
    ax.plot(cpus, [n / 8.0 for n in cpus], color="#888888", ls=":", lw=1, label="Ideal linear")
    for method in ("partinet", "cryolo"):
        pts = {r["cpus"]: r["wall_seconds"] for r in ok_detect(rows, "exp4_raw_cpu", method)}
        if 8 not in pts:
            continue
        base = pts[8]
        xs = sorted(pts)
        ys = [base / pts[c] for c in xs]
        ax.plot(xs, ys, color=COLORS[method], marker="o", label=LABELS[method], lw=1.4)
    ax.set_xlabel("CPUs")
    ax.set_ylabel("Speedup vs 8 CPUs")
    ax.set_title("CPU scaling efficiency")
    ax.set_xticks(cpus)
    ax.set_xlim(6, 70)
    ax.set_ylim(0, 8.5)
    ax.legend(loc="upper left", frameon=False)

    fig.suptitle("Scaling efficiency (wall time)", y=1.03)
    fig.text(
        0.0,
        -0.08,
        "Topaz omitted: single-GPU only in experiment 1; CPU runs not finished. "
        "Values below the dotted line are sub-linear.",
        fontsize=7,
        wrap=True,
    )
    save(fig, outdir, "fig4_speedup")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--csv",
        default=str(Path(__file__).resolve().parents[1] / "results" / "timings.csv"),
    )
    parser.add_argument(
        "--outdir",
        default=str(Path(__file__).resolve().parents[1] / "results" / "figures"),
    )
    args = parser.parse_args()
    csv_path = Path(args.csv)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rows = load_csv(csv_path)
    style()
    plot_gpu(rows, outdir)
    plot_cpu(rows, outdir)
    plot_pipelines(rows, outdir)
    plot_speedup(rows, outdir)


if __name__ == "__main__":
    main()
