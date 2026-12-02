#!/usr/bin/env python3
"""exp6 2D-class panel: one row per PartiNet confidence threshold, the N most-populated CryoSPARC 2D
classes (final iteration) sorted by particle count, each labelled with its particle count; each row
labelled with the threshold and total classified particles. Single page, sized to drop into a main figure.

Also writes results/exp6_2d_class_counts.csv (every class: threshold, job, class, particles, res_A).

    python3 scripts/plot_exp6_2d.py [--top 10] [--crop 48] [--width 7.2]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from plot_pick_scores import INK, MUTED  # noqa: E402
from plot_timings import save, style  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "exp6_conf_sweep" / "cs_manifest.json"
PROJECT_DIR = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/EMPIAR_10676/"
                  "CS-empiar-10676-partinet-computation")
BEST = "0.10"  # best-F1 threshold, highlighted


def final_iter(job_dir: Path, job: str) -> str:
    its = sorted(job_dir.glob(f"{job}_*_class_averages.mrc"), key=lambda p: int(p.name.split("_")[1]))
    if not its:
        raise SystemExit(f"no class averages in {job_dir}")
    return its[-1].name.split("_")[1]


def load_job(job: str) -> dict:
    d = PROJECT_DIR / job
    it = final_iter(d, job)
    meta = np.load(d / f"{job}_{it}_class_averages.cs")
    n_cls = len(meta)
    ny, nx = (int(v) for v in meta["blob/shape"][0])
    with (d / f"{job}_{it}_class_averages.mrc").open("rb") as f:
        hdr = np.frombuffer(f.read(1024), dtype=np.int32)
        if hdr[3] != 2:
            raise SystemExit(f"{job}: unexpected MRC mode {hdr[3]}")
        f.seek(1024 + int(hdr[23]))  # skip extended header
        stack = np.frombuffer(f.read(), dtype=np.float32)[: n_cls * ny * nx].reshape(n_cls, ny, nx)
    parts = np.load(d / f"{job}_{it}_particles.cs")
    counts = np.bincount(parts["alignments2D/class"], minlength=n_cls)
    rej = d / f"{job}_particles_rejected.cs"
    return {
        "job": job, "stack": stack, "counts": counts, "res": meta["blob/res_A"],
        "psize": float(meta["blob/psize_A"][0]), "n": int(counts.sum()),
        "rejected": len(np.load(rej)) if rej.exists() else 0,
    }


def crop(img: np.ndarray, size: int) -> np.ndarray:
    cy, cx = img.shape[0] // 2, img.shape[1] // 2
    h = size // 2
    return img[cy - h: cy + h, cx - h: cx + h]


def norm(img: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(img, (1, 99.5))
    return np.clip((img - lo) / (hi - lo + 1e-9), 0, 1)


def fmt_n(n: int) -> str:
    if n >= 1e6:
        return f"{n / 1e6:.2f}M"
    if n >= 1e4:
        return f"{n / 1e3:.0f}k"
    if n >= 1e3:
        return f"{n / 1e3:.1f}k"
    return f"{n}"


def draw_grid(fig, left: float, top: float, width: float, rows: list, n_cols: int, crop_px: int,
              label_w: float = 0.95, label_fmt: str = "t = {t}", count_fs: float = 6.5,
              label_fs: float = 7.5) -> float:
    """Draw class rows into `fig`, in inches from the figure's bottom-left. Returns the bottom (in)."""
    W, H = fig.get_figwidth(), fig.get_figheight()
    cell = (width - label_w) / n_cols
    row_h = cell + 0.16
    for i, (t, r) in enumerate(rows):
        y_top = top - i * row_h
        order = np.argsort(-r["counts"], kind="stable")[:n_cols]
        bold = "bold" if t == BEST else "normal"
        fig.text(left / W, (y_top - cell * 0.42) / H, label_fmt.format(t=t), fontsize=label_fs,
                 fontweight=bold, color=INK, va="bottom")
        fig.text(left / W, (y_top - cell * 0.5) / H, f"{r['n']:,} particles", fontsize=count_fs,
                 color=MUTED, va="top")
        for j, c in enumerate(order):
            x0 = left + label_w + j * cell
            ax = fig.add_axes([(x0 + 0.02 * cell) / W, (y_top - cell) / H, 0.96 * cell / W, 0.96 * cell / H])
            ax.imshow(norm(crop(r["stack"][c], crop_px)), cmap="gray", vmin=0, vmax=1, interpolation="lanczos")
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(False)
            fig.text((x0 + 0.5 * cell) / W, (y_top - cell - 0.02) / H, fmt_n(int(r["counts"][c])),
                     fontsize=count_fs, color=INK, ha="center", va="top")
    return top - len(rows) * row_h


def load_rows(thresholds: list[str] | None = None) -> list:
    jobs = json.loads(MANIFEST.read_text())["jobs"]
    keys = sorted(k for k in jobs if k.startswith("class2d_"))
    return [(k.split("_")[1], load_job(jobs[k])) for k in keys
            if thresholds is None or k.split("_")[1] in thresholds]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=10, help="classes per row")
    ap.add_argument("--crop", type=int, default=48, help="central crop (px) of each 80 px class average")
    ap.add_argument("--width", type=float, default=7.2, help="figure width (in)")
    ap.add_argument("--outdir", default=str(ROOT / "results" / "figures"))
    args = ap.parse_args()

    jobs = json.loads(MANIFEST.read_text())["jobs"]
    rows = []
    for key in sorted(k for k in jobs if k.startswith("class2d_")):
        t = key.split("_")[1]
        rows.append((t, load_job(jobs[key])))

    with (ROOT / "results" / "exp6_2d_class_counts.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["conf", "job", "class", "particles", "frac", "res_A"])
        for t, r in rows:
            for c in np.argsort(-r["counts"], kind="stable"):
                w.writerow([t, r["job"], int(c), int(r["counts"][c]), f"{r['counts'][c] / r['n']:.5f}",
                            f"{r['res'][c]:.2f}"])

    style()
    n_rows, n_cols = len(rows), args.top
    label_w = 1.05  # inches for the row labels
    cell = (args.width - label_w) / n_cols
    row_h = cell * 1.32  # room for the count under each image
    fig = plt.figure(figsize=(args.width, n_rows * row_h + 0.35))
    H = fig.get_figheight()
    for i, (t, r) in enumerate(rows):
        top = H - 0.3 - i * row_h  # inches from bottom to the row's top
        order = np.argsort(-r["counts"], kind="stable")[:n_cols]
        bold = "bold" if t == BEST else "normal"
        fig.text(0.02 / args.width, (top - cell * 0.42) / H, f"conf > {t}", fontsize=8, fontweight=bold,
                 color=INK, va="bottom")
        fig.text(0.02 / args.width, (top - cell * 0.48) / H, f"{r['n']:,} particles", fontsize=7,
                 color=MUTED, va="top")
        for j, c in enumerate(order):
            x0 = (label_w + j * cell) / args.width
            ax = fig.add_axes([x0 + 0.02 * cell / args.width, (top - cell) / H,
                               0.96 * cell / args.width, 0.96 * cell / H])
            ax.imshow(norm(crop(r["stack"][c], args.crop)), cmap="gray", vmin=0, vmax=1,
                      interpolation="lanczos")
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(False)
            fig.text(x0 + 0.5 * cell / args.width, (top - cell - 0.03) / H, fmt_n(int(r["counts"][c])),
                     fontsize=6.5, color=INK, ha="center", va="top")
    psize = rows[0][1]["psize"]
    fig.text(label_w / args.width, (H - 0.12) / H,
             f"Top {n_cols} of {len(rows[0][1]['counts'])} 2D classes by particle count "
             f"(box {args.crop * psize:.0f} Å shown)", fontsize=7, color=MUTED, va="center")
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    save(fig, outdir, "exp6_2d_classes")
    for t, r in rows:
        top = r["counts"][np.argsort(-r["counts"])[:n_cols]]
        print(f"conf>{t} {r['job']} n={r['n']:,} rejected={r['rejected']:,} top{n_cols}={top.sum() / r['n']:.1%}")


if __name__ == "__main__":
    main()
