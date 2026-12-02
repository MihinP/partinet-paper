#!/usr/bin/env python3
"""Score picker runs whose pick files are on disk and upsert their rows in results/pick_scores.csv.

score_picks.py rescores everything, but most pick files from earlier experiments are no longer
on disk, so this only touches the runs listed in RUNS. Runs whose pick file does not exist yet are
skipped. CryoSPARC-denoised micrographs are binned, so their coordinates are scaled to the
5760x4092 picking frame using the header of one denoised micrograph.

    python3 scripts/rescore_runs.py [run_name ...]
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import mrcfile
import numpy as np

from score_picks import OUT_CSV, RADIUS, REF_STAR, ROOT, fmt, load_cryolo_dir, load_named_star, load_reference, mic_key, score

EXP7 = ROOT / "exp7_cross_denoise"
PICKS = EXP7 / "picks"
CS_INPUT = EXP7 / "inputs" / "cryosparc"
FULL_SIZE = (5760, 4092)

# run name -> (loader, path, uses CryoSPARC-binned coordinates)
RUNS = {
    "topaz_janni_pretrained": ("topaz", PICKS / "topaz_janni_pretrained/predicted_particles.txt", False),
    "topaz_janni_trained": ("topaz", PICKS / "topaz_janni_trained/predicted_particles.txt", False),
    "topaz_partinet": ("topaz", PICKS / "topaz_partinet/predicted_particles.txt", False),
    "topaz_topaz_pretrained": ("topaz", PICKS / "topaz_topaz_pretrained/predicted_particles.txt", False),
    "topaz_topaz_trained": ("topaz", PICKS / "topaz_topaz_trained/predicted_particles.txt", False),
    "topaz_cryosparc": ("topaz", PICKS / "topaz_cryosparc/predicted_particles.txt", True),
    "cryolo_partinet": ("cryolo", PICKS / "cryolo_partinet/boxfiles/STAR", False),
    "cryolo_topaz_pretrained": ("cryolo", PICKS / "cryolo_topaz_pretrained/boxfiles/STAR", False),
    "cryolo_topaz_trained": ("cryolo", PICKS / "cryolo_topaz_trained/boxfiles/STAR", False),
    "cryolo_cryosparc": ("cryolo", PICKS / "cryolo_cryosparc/boxfiles/STAR", True),
    "partinet_janni_pretrained_gpu4": ("star", PICKS / "partinet_janni_pretrained/partinet_particles.star", False),
    "partinet_topaz_pretrained_gpu4": ("star", PICKS / "partinet_topaz_pretrained/partinet_particles.star", False),
    "partinet_topaz_trained_gpu4": ("star", PICKS / "partinet_topaz_trained/partinet_particles.star", False),
    "partinet_cryosparc_j125_gpu4": ("star", PICKS / "partinet_cryosparc/partinet_particles.star", True),
    # Older runs whose pick files survived the 2026-11-11 purge.
    "cryolo_pretrained_denoise": ("cryolo", ROOT / "exp2_pretrained_denoise/cryolo/detect/boxfiles/STAR", False),
    "cryolo_trained_denoise": ("cryolo", ROOT / "exp3_trained_denoise/cryolo/detect/boxfiles/STAR", False),
    # PartiNet + PartiNet denoise on the J99 micrographs (exp6 sweep at the default conf 0.1).
    "partinet_denoise_j99": ("star", ROOT / "exp6_conf_sweep/stars/partinet_conf_0.10.star", False),
    # Raw-micrograph and trained-JANNI reruns on J99 (submit_exp7_raw.sh).
    "partinet_raw_gpu4": ("star", PICKS / "partinet_raw/partinet_particles.star", False),
    "cryolo_raw": ("cryolo", PICKS / "cryolo_raw/boxfiles/STAR", False),
    "topaz_raw": ("topaz", PICKS / "topaz_raw/predicted_particles.txt", False),
    "partinet_janni_trained_gpu4": ("star", PICKS / "partinet_janni_trained/partinet_particles.star", False),
    # CryoTransformer / CryoSegNet on J99 float32 micrographs, venv runtime (submit_exp7_ct_csgn.sh).
    "cryotransformer": ("star", PICKS / "cryotransformer/predictions/*/*star_file.star", False),
    "cryosegnet": ("star", PICKS / "cryosegnet/star_files/exp7_cross_denoise.star", False),
}
DENOISED_SUFFIX = re.compile(r"(_patch_aligned_doseweighted)?_denoised$")


def load_topaz_any(path: Path) -> dict[str, np.ndarray]:
    """Topaz extract output. Unlike score_picks.load_topaz, tolerates the header-only file of an empty run."""
    grouped: dict[str, list[tuple[float, float]]] = {}
    with path.open() as handle:
        header = handle.readline().split()
        xi, yi, mi = header.index("x_coord"), header.index("y_coord"), header.index("image_name")
        for line in handle:
            parts = line.split()
            if len(parts) > max(xi, yi, mi):
                grouped.setdefault(mic_key(parts[mi]), []).append((float(parts[xi]), float(parts[yi])))
    return {key: np.asarray(pts, dtype=np.float64) for key, pts in grouped.items()}


def cryosparc_scale() -> tuple[float, float]:
    sample = next(iter(sorted(CS_INPUT.glob("*.mrc"))), None)
    if sample is None:
        raise SystemExit(f"no CryoSPARC-denoised micrographs in {CS_INPUT}")
    with mrcfile.open(sample, permissive=True, header_only=True) as m:
        nx, ny = int(m.header.nx), int(m.header.ny)
    return FULL_SIZE[0] / nx, FULL_SIZE[1] / ny


def normalise(predictions: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Drop the CryoSPARC denoiser's filename suffix so keys match the reference."""
    return {DENOISED_SUFFIX.sub("", key): pts for key, pts in predictions.items()}


def load(kind: str, path: Path) -> dict[str, np.ndarray]:
    if kind == "topaz":
        return load_topaz_any(path)
    if kind == "cryolo":
        return load_cryolo_dir(path)
    return load_named_star(path)


def main() -> None:
    wanted = sys.argv[1:] or list(RUNS)
    unknown = [name for name in wanted if name not in RUNS]
    if unknown:
        raise SystemExit(f"unknown runs: {unknown}")

    fields = ["run", "tp", "fp", "fn", "n_pred", "n_ref", "n_ref_mics", "n_pred_mics_scored",
              "precision", "recall", "f1", "n_particles"]
    rows = []
    if OUT_CSV.exists():
        with OUT_CSV.open(newline="") as handle:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames or fields
            rows = list(reader)

    reference = load_reference(REF_STAR)
    print(f"radius {RADIUS:g} px -> {OUT_CSV}")
    for name in wanted:
        kind, path, binned = RUNS[name]
        if "*" in str(path):
            hits = sorted(Path("/").glob(str(path).lstrip("/")))
            if len(hits) > 1:
                raise SystemExit(f"{name}: several matches for {path}: {hits}")
            path = hits[0] if hits else path
        if not path.exists():
            print(f"{name}: skip, {path} does not exist")
            continue
        predictions = normalise(load(kind, path))
        if binned:
            sx, sy = cryosparc_scale()
            predictions = {key: pts * np.array([sx, sy]) for key, pts in predictions.items()}
            print(f"{name}: scaled coordinates by ({sx:.4f}, {sy:.4f})")
        n_all = sum(len(v) for v in predictions.values())
        result = score(reference, predictions)
        result["run"] = name
        result["n_particles"] = n_all
        print(
            f"{name}: predictions={n_all} mics={len(predictions)} "
            f"P={fmt(result['precision'])} R={fmt(result['recall'])} F1={fmt(result['f1'])} "
            f"mics_scored={result['n_pred_mics_scored']}"
        )
        new = {key: fmt(val) if isinstance(val, float) else val for key, val in result.items()}
        matches = [i for i, row in enumerate(rows) if row["run"] == name]
        if matches:
            rows[matches[0]] = new
        else:
            rows.append(new)

    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {OUT_CSV}")


if __name__ == "__main__":
    main()
