#!/usr/bin/env python3
"""Precision, recall, and F1 of picker coordinates against EMPIAR-10676 reference particles.

Reference coordinates are on a grid half the size of the 5760x4092 picking
micrographs, so they are multiplied by 2. Their y axis also runs the other way from the
micrograph arrays the pickers read (crYOLO, Topaz and PartiNet all agree with each other), so
y is flipped to REF_HEIGHT - y; found 2026-11-16, scores before that date are invalid.
A true positive is a one-to-one pair
whose centers are within 250 px (half of a 500 px box). Predictions on
micrographs that are not in the reference are ignored.
"""
from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path

import numpy as np

RADIUS = float(os.environ.get("SCORE_RADIUS", "250"))
REF_SCALE = 2.0
REF_HEIGHT = 4092.0
ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
REF_STAR = Path(
    "/vast/scratch/users/perera.m/v2_revisions_partinet/EMPIAR_10676/data/apoF_set2_data.star"
)
OUT_CSV = Path(os.environ.get("SCORE_CSV", str(ROOT / "results" / "pick_scores.csv")))

UID_RE = re.compile(r"^\d{8,}_")


def mic_key(name: str) -> str:
    base = Path(name).name
    for ext in (".mrc", ".mrcs", ".star", ".txt"):
        if base.lower().endswith(ext):
            base = base[: -len(ext)]
            break
    base = UID_RE.sub("", base)
    base = base.replace(".", "_")
    base = re.sub(r"_patch_aligned_(doseweighted|denoised)$", "", base)
    return base


def iter_star_rows(path: Path):
    """Yield (columns, values) for each data block row."""
    columns: list[str] = []
    in_loop = False
    with path.open() as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.startswith("data_"):
                columns = []
                in_loop = False
                continue
            if stripped == "loop_":
                columns = []
                in_loop = True
                continue
            if in_loop and stripped.startswith("_"):
                columns.append(stripped.split()[0])
                continue
            if in_loop and columns:
                yield columns, stripped.split()


def load_reference(path: Path) -> dict[str, np.ndarray]:
    grouped: dict[str, list[tuple[float, float]]] = {}
    for columns, values in iter_star_rows(path):
        if "_rlnCoordinateX" not in columns or "_rlnMicrographName" not in columns:
            continue
        xi = columns.index("_rlnCoordinateX")
        yi = columns.index("_rlnCoordinateY")
        mi = columns.index("_rlnMicrographName")
        key = mic_key(values[mi])
        grouped.setdefault(key, []).append(
            (float(values[xi]) * REF_SCALE, REF_HEIGHT - float(values[yi]) * REF_SCALE)
        )
    return {key: np.asarray(pts, dtype=np.float64) for key, pts in grouped.items()}


def add_point(grouped: dict[str, list[tuple[float, float]]], key: str, x: float, y: float) -> None:
    grouped.setdefault(key, []).append((x, y))


def load_named_star(path: Path) -> dict[str, np.ndarray]:
    grouped: dict[str, list[tuple[float, float]]] = {}
    for columns, values in iter_star_rows(path):
        if "_rlnCoordinateX" not in columns:
            continue
        xi = columns.index("_rlnCoordinateX")
        yi = columns.index("_rlnCoordinateY")
        if "_rlnMicrographName" in columns:
            key = mic_key(values[columns.index("_rlnMicrographName")])
            x, y = float(values[xi]), float(values[yi])
        else:
            raise ValueError(f"{path} has coordinates but no micrograph name")
        add_point(grouped, key, x, y)
    return {key: np.asarray(pts, dtype=np.float64) for key, pts in grouped.items()}


def load_cryolo_dir(directory: Path) -> dict[str, np.ndarray]:
    grouped: dict[str, list[tuple[float, float]]] = {}
    for path in sorted(directory.glob("*.star")):
        key = mic_key(path.name)
        for columns, values in iter_star_rows(path):
            if "_rlnCoordinateX" not in columns:
                continue
            xi = columns.index("_rlnCoordinateX")
            yi = columns.index("_rlnCoordinateY")
            add_point(grouped, key, float(values[xi]), float(values[yi]))
    return {key: np.asarray(pts, dtype=np.float64) for key, pts in grouped.items()}


def load_topaz(path: Path) -> dict[str, np.ndarray]:
    grouped: dict[str, list[tuple[float, float]]] = {}
    with path.open() as handle:
        header = handle.readline().split()
        xi, yi, mi = header.index("x_coord"), header.index("y_coord"), header.index("image_name")
        for line in handle:
            parts = line.split()
            if len(parts) <= max(xi, yi, mi):
                continue
            add_point(grouped, mic_key(parts[mi]), float(parts[xi]), float(parts[yi]))
    return {key: np.asarray(pts, dtype=np.float64) for key, pts in grouped.items()}


def match_mic(ref: np.ndarray, pred: np.ndarray, radius: float) -> tuple[int, int]:
    """Return (true positives, false positives) for one micrograph."""
    if len(pred) == 0:
        return 0, 0
    if len(ref) == 0:
        return 0, len(pred)
    diff = ref[:, None, :] - pred[None, :, :]
    dist = np.sqrt(np.einsum("ijk,ijk->ij", diff, diff))
    ii, jj = np.nonzero(dist < radius)
    if len(ii) == 0:
        return 0, len(pred)
    order = np.argsort(dist[ii, jj], kind="mergesort")
    used_ref = np.zeros(len(ref), dtype=bool)
    used_pred = np.zeros(len(pred), dtype=bool)
    tp = 0
    for k in order:
        i = ii[k]
        j = jj[k]
        if used_ref[i] or used_pred[j]:
            continue
        used_ref[i] = True
        used_pred[j] = True
        tp += 1
    return tp, int(np.count_nonzero(~used_pred))


def score(reference: dict[str, np.ndarray], predictions: dict[str, np.ndarray]) -> dict[str, float]:
    tp = 0
    fp = 0
    n_pred = 0
    n_ref = sum(len(pts) for pts in reference.values())
    matched_mics = 0
    for key, ref in reference.items():
        pred = predictions.get(key)
        if pred is None:
            continue
        matched_mics += 1
        n_pred += len(pred)
        mic_tp, mic_fp = match_mic(ref, pred, RADIUS)
        tp += mic_tp
        fp += mic_fp
    fn = n_ref - tp
    precision = tp / n_pred if n_pred else float("nan")
    recall = tp / n_ref if n_ref else float("nan")
    if np.isnan(precision) or np.isnan(recall) or (precision + recall) == 0:
        f1 = float("nan") if np.isnan(precision) or np.isnan(recall) else 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "n_pred": n_pred,
        "n_ref": n_ref,
        "n_ref_mics": len(reference),
        "n_pred_mics_scored": matched_mics,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def cryotransformer_star() -> Path:
    root = ROOT / "exp1_raw_gpu/cryotransformer/gpu1/predictions"
    matches = sorted(root.glob("*/*star_file.star"))
    if len(matches) != 1:
        raise SystemExit(f"expected one CryoTransformer star, found {matches}")
    return matches[0]


def runs() -> list[tuple[str, dict[str, np.ndarray]]]:
    loaded: list[tuple[str, dict[str, np.ndarray]]] = []
    for n in (1, 2, 3, 4):
        loaded.append(
            (
                f"partinet_raw_gpu{n}",
                load_named_star(ROOT / f"exp1_raw_gpu/partinet/gpu{n}/partinet_particles.star"),
            )
        )
    for n in (1, 2, 3, 4):
        loaded.append(
            (
                f"cryolo_raw_gpu{n}",
                load_cryolo_dir(ROOT / f"exp1_raw_gpu/cryolo/gpu{n}/boxfiles/STAR"),
            )
        )
    loaded.append(("topaz_raw", load_topaz(ROOT / "exp1_raw_gpu/topaz/gpu1/predicted_particles.txt")))
    loaded.append(
        (
            "cryosegnet",
            load_named_star(ROOT / "exp1_raw_gpu/cryosegnet/gpu1/star_files/compute_ablation.star"),
        )
    )
    loaded.append(("cryotransformer", load_named_star(cryotransformer_star())))
    loaded.append(
        (
            "partinet_denoise",
            load_named_star(
                ROOT / "exp2_pretrained_denoise/partinet/detect/partinet_particles.star"
            ),
        )
    )
    loaded.append(
        (
            "cryolo_pretrained_denoise",
            load_cryolo_dir(ROOT / "exp2_pretrained_denoise/cryolo/detect/boxfiles/STAR"),
        )
    )
    loaded.append(
        (
            "topaz_pretrained_denoise",
            load_topaz(ROOT / "exp2_pretrained_denoise/topaz/detect/predicted_particles.txt"),
        )
    )
    loaded.append(
        (
            "topaz_trained_denoise",
            load_topaz(ROOT / "exp3_trained_denoise/topaz/detect/predicted_particles.txt"),
        )
    )
    return loaded


def extra_runs() -> list[tuple[str, dict[str, np.ndarray]]]:
    """Finished runs that were not in the first score table.

    Topaz CPU 64 is still preprocessing and has no particle file.
    """
    loaded: list[tuple[str, dict[str, np.ndarray]]] = []
    loaded.append(
        (
            "cryolo_trained_denoise",
            load_cryolo_dir(ROOT / "exp3_trained_denoise/cryolo/detect/boxfiles/STAR"),
        )
    )
    for n in (8, 16, 32, 64):
        loaded.append(
            (
                f"partinet_raw_cpu{n}",
                load_named_star(ROOT / f"exp4_raw_cpu/partinet/cpu{n}/partinet_particles.star"),
            )
        )
    for n in (8, 16, 32, 64):
        loaded.append(
            (
                f"cryolo_raw_cpu{n}",
                load_cryolo_dir(ROOT / f"exp4_raw_cpu/cryolo/cpu{n}/boxfiles/STAR"),
            )
        )
    for n in (8, 16, 32):
        loaded.append(
            (
                f"topaz_raw_cpu{n}",
                load_topaz(ROOT / f"exp4_raw_cpu/topaz/cpu{n}/predicted_particles.txt"),
            )
        )
    return loaded


def append_scores() -> None:
    print(f"loading reference {REF_STAR}", flush=True)
    reference = load_reference(REF_STAR)
    existing: list[dict[str, str]] = []
    fields = [
        "run",
        "tp",
        "fp",
        "fn",
        "n_pred",
        "n_ref",
        "n_ref_mics",
        "n_pred_mics_scored",
        "precision",
        "recall",
        "f1",
        "n_particles",
    ]
    if OUT_CSV.is_file():
        with OUT_CSV.open(newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                existing.append(row)
    have = {row["run"] for row in existing}
    new_rows = []
    for name, predictions in extra_runs():
        if name in have:
            print(f"skip {name} (already scored)", flush=True)
            continue
        n_all = sum(len(v) for v in predictions.values())
        print(f"scoring {name} predictions={n_all} mics={len(predictions)}", flush=True)
        result = score(reference, predictions)
        result["run"] = name
        result["n_particles"] = n_all
        new_rows.append(result)
        print(
            f"  tp={result['tp']} fp={result['fp']} fn={result['fn']} "
            f"P={fmt(result['precision'])} R={fmt(result['recall'])} F1={fmt(result['f1'])} "
            f"mics_scored={result['n_pred_mics_scored']}",
            flush=True,
        )
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in existing:
            writer.writerow(row)
        for row in new_rows:
            writer.writerow(
                {
                    key: fmt(row[key]) if key in {"precision", "recall", "f1"} else row[key]
                    for key in fields
                }
            )
    print(f"wrote {OUT_CSV} (+{len(new_rows)} rows)", flush=True)


def fmt(value: float) -> str:
    if isinstance(value, float) and np.isnan(value):
        return ""
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def main() -> None:
    print(f"loading reference {REF_STAR}", flush=True)
    reference = load_reference(REF_STAR)
    n_ref = sum(len(v) for v in reference.values())
    print(f"reference particles={n_ref} micrographs={len(reference)}", flush=True)

    rows = []
    fields = [
        "run",
        "tp",
        "fp",
        "fn",
        "n_pred",
        "n_ref",
        "n_ref_mics",
        "n_pred_mics_scored",
        "precision",
        "recall",
        "f1",
    ]
    for name, predictions in runs():
        n_all = sum(len(v) for v in predictions.values())
        print(f"scoring {name} predictions={n_all} mics={len(predictions)}", flush=True)
        result = score(reference, predictions)
        result["run"] = name
        rows.append(result)
        print(
            f"  tp={result['tp']} fp={result['fp']} fn={result['fn']} "
            f"P={fmt(result['precision'])} R={fmt(result['recall'])} F1={fmt(result['f1'])} "
            f"mics_scored={result['n_pred_mics_scored']}",
            flush=True,
        )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: fmt(row[key]) if key in {"precision", "recall", "f1"} else row[key] for key in fields})
    print(f"wrote {OUT_CSV}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--append":
        append_scores()
    else:
        main()
