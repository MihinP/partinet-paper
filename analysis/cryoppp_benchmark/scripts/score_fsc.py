#!/usr/bin/env python3
"""Map-to-reference and map-to-model FSC for the aligned picker maps.

Resolutions are FSC crossings in shells finer than COARSE_A; min_fsc_ref_coarse
reports the lowest map-to-reference FSC in the coarser shells.

Uses the unfiltered aligned maps written by
`score_map_correlations.py --gsfsc` (correlations_gsfsc/full/), whose poses
are refined down to each map's GS-FSC.

Map-to-reference FSC is computed here inside the shared reference mask.
Map-to-model FSC comes from phenix.mtriage (load the phenix module first).
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_map_correlations as fit  # noqa: E402

ROOT = fit.ROOT
REFS = fit.REFS
FULL = ROOT / "correlations_gsfsc" / "full"
WORK = ROOT / "fsc"
CSV_PATH = ROOT / "correlations_fsc.csv"
N_WORKERS = 2
# Shells coarser than this reflect the molecular envelope (solvent, micelle, mask),
# not resolution; the crossing is searched only in finer shells.
COARSE_A = 30.0

MTRIAGE_05 = re.compile(
    r"FSC\(map,model map\)=0\.5\s*:\s*(\S+)\s+(\S+)"
)
MTRIAGE_0143 = re.compile(
    r"FSC\(map,model map\)=0\.143\s*:\s*(\S+)\s+(\S+)"
)


def fsc_curve(a: np.ndarray, b: np.ndarray, apix: float) -> tuple[np.ndarray, np.ndarray]:
    fa = np.fft.rfftn(a.astype(np.float64))
    fb = np.fft.rfftn(b.astype(np.float64))
    nx, ny, nz = a.shape
    kx = np.fft.fftfreq(nx) * nx
    ky = np.fft.fftfreq(ny) * ny
    kz = np.fft.rfftfreq(nz) * nz
    # Shells in units of the smallest box dimension so a non-cubic box still has one shell per voxel.
    n_ref = min(nx, ny, nz)
    rad = np.sqrt(
        (kx[:, None, None] * n_ref / nx) ** 2
        + (ky[None, :, None] * n_ref / ny) ** 2
        + (kz[None, None, :] * n_ref / nz) ** 2
    )
    shell = np.rint(rad).astype(np.int64)
    n_shell = n_ref // 2
    keep = shell < n_shell
    s = shell[keep]
    cross = np.bincount(s, weights=np.real(fa[keep] * np.conj(fb[keep])), minlength=n_shell)
    pa = np.bincount(s, weights=np.abs(fa[keep]) ** 2, minlength=n_shell)
    pb = np.bincount(s, weights=np.abs(fb[keep]) ** 2, minlength=n_shell)
    with np.errstate(invalid="ignore", divide="ignore"):
        curve = cross / np.sqrt(pa * pb)
    freq = np.arange(n_shell) / (n_ref * apix)
    return freq, curve


def crossing(freq: np.ndarray, curve: np.ndarray, threshold: float, start_A: float | None = None) -> float:
    """Resolution (Å) where the FSC first drops below threshold, linearly interpolated.

    With start_A, shells coarser than start_A are skipped.
    """
    first = 1
    if start_A is not None:
        first = max(1, int(np.searchsorted(freq, 1.0 / start_A)))
    for i in range(first, len(curve)):
        if not np.isfinite(curve[i]):
            continue
        if curve[i] < threshold:
            f0, f1 = freq[i - 1], freq[i]
            c0, c1 = curve[i - 1], curve[i]
            if c0 == c1:
                f = f1
            else:
                f = f0 + (threshold - c0) * (f1 - f0) / (c1 - c0)
            return float(1.0 / f) if f > 0 else float("inf")
    return float(1.0 / freq[-1])


REF_CURVES: dict[Path, tuple[np.ndarray, np.ndarray]] = {}  # aligned map -> (freq, map-vs-EMD FSC), for --curves-dir


def map_ref_fsc(aligned: Path, emd: fit.Volume, mask: np.ndarray) -> dict:
    mov = fit.load_volume(aligned)
    if mov.data.shape != emd.data.shape:
        raise RuntimeError(f"{aligned.name} is not on the EMD grid")
    apix = float(np.mean(emd.apix))
    freq, curve = fsc_curve(mov.data * mask, emd.data * mask, apix)
    REF_CURVES[aligned] = (freq, curve)
    coarse = (freq > 0) & (freq < 1.0 / COARSE_A)
    return {
        "d_fsc_ref_05": crossing(freq, curve, 0.5, COARSE_A),
        "d_fsc_ref_0143": crossing(freq, curve, 0.143, COARSE_A),
        "min_fsc_ref_coarse": float(np.nanmin(curve[coarse])),
    }


def parse_float(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return float("nan")


def map_model_fsc(aligned: Path, model: Path, work: Path, resolution: float) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    log = work / "mtriage.log"
    cached = log.exists() and MTRIAGE_05.search(log.read_text())
    if not cached or cached.group(1) == "None":
        # mtriage turns off every model FSC when its map-only d99 estimate is above 10 Å,
        # which happens for filtered CryoSPARC maps well below that GS-FSC.
        proc = subprocess.run(
            [
                "phenix.mtriage",
                str(aligned),
                str(model),
                f"resolution={resolution}",
                "compute.d99=False",
            ],
            cwd=work,
            text=True,
            capture_output=True,
        )
        log.write_text(proc.stdout + "\n" + proc.stderr)
        if proc.returncode != 0:
            raise RuntimeError(f"phenix.mtriage failed for {aligned.name}\n{proc.stderr[-2000:]}")
    text = log.read_text()
    m05 = MTRIAGE_05.search(text)
    m0143 = MTRIAGE_0143.search(text)
    if not m05 or not m0143:
        raise RuntimeError(f"no model FSC in {log}")
    return {
        "d_fsc_model_05": parse_float(m05.group(1)),
        "d_fsc_model_05_unmasked": parse_float(m05.group(2)),
        "d_fsc_model_0143": parse_float(m0143.group(1)),
    }


def model_path(pdb: str) -> Path:
    fitted = REFS / f"{pdb}_fitted.cif"
    return fitted if fitted.exists() else REFS / f"{pdb}.cif"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=ROOT / "correlations_gsfsc.csv")
    parser.add_argument("--full", type=Path, default=FULL)
    parser.add_argument("--out-csv", type=Path, default=CSV_PATH)
    parser.add_argument("--work", type=Path, default=WORK, help="mtriage work dir (default ROOT/fsc)")
    parser.add_argument("--curves-dir", type=Path, help="also save per-map FSC curves (.npz) here")
    args = parser.parse_args()

    datasets = {row["EMPIAR"]: row for row in csv.DictReader((ROOT / "dataset_reference.csv").open())}
    rows = list(csv.DictReader(args.csv.open()))

    ref_scores: dict[tuple[str, str, str], dict] = {}
    for empiar in dict.fromkeys(row["dataset"] for row in rows):
        ds = datasets[empiar]
        print(f"EMPIAR-{empiar}: map-to-reference FSC", flush=True)
        emd = fit.load_volume(REFS / f"emd_{ds['EMD']}.map")
        mask = fit.load_volume(args.full / f"{empiar}_mask.mrc").data
        for row in rows:
            if row["dataset"] != empiar:
                continue
            aligned = args.full / f"{empiar}_{row['picker']}_J{row['job']}.mrc"
            ref_scores[(empiar, row["picker"], row["job"])] = map_ref_fsc(aligned, emd, mask)
        del emd, mask

    model_scores: dict[tuple[str, str, str], dict] = {}
    with ThreadPoolExecutor(max_workers=N_WORKERS) as pool:
        futures = {}
        for row in rows:
            key = (row["dataset"], row["picker"], row["job"])
            aligned = args.full / f"{key[0]}_{key[1]}_J{key[2]}.mrc"
            model = model_path(datasets[key[0]]["PDB"])
            work = args.work / f"{key[0]}_{key[1]}_J{key[2]}"
            futures[pool.submit(map_model_fsc, aligned, model, work, float(row["gsfsc"]))] = key
        for fut in as_completed(futures):
            key = futures[fut]
            model_scores[key] = fut.result()
            print(f"{key[0]} {key[1]} J{key[2]}: model FSC0.5 {model_scores[key]['d_fsc_model_05']:.2f} A", flush=True)

    if args.curves_dir:
        # map-vs-EMD curve from map_ref_fsc + mtriage map-vs-model curves (columns: 1/A, FSC)
        args.curves_dir.mkdir(parents=True, exist_ok=True)
        for row in rows:
            name = f"{row['dataset']}_{row['picker']}_J{row['job']}"
            freq, curve = REF_CURVES[args.full / f"{name}.mrc"]
            work = args.work / name
            np.savez(
                args.curves_dir / f"{name}.npz",
                ref_freq=freq,
                ref_fsc=curve,
                model_masked=np.loadtxt(work / "fsc_model.masked.mtriage.log"),
                model_unmasked=np.loadtxt(work / "fsc_model.unmasked.mtriage.log"),
            )
        print(f"Saved {len(rows)} FSC curve files to {args.curves_dir}")

    fields = [
        "dataset",
        "picker",
        "job",
        "gsfsc",
        "hand",
        "d_fsc_ref_05",
        "d_fsc_ref_0143",
        "min_fsc_ref_coarse",
        "d_fsc_model_05",
        "d_fsc_model_05_unmasked",
        "d_fsc_model_0143",
    ]
    with args.out_csv.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            key = (row["dataset"], row["picker"], row["job"])
            rec = {
                "dataset": row["dataset"],
                "picker": row["picker"],
                "job": row["job"],
                "gsfsc": row["gsfsc"],
                "hand": row["hand"],
            }
            rec.update({k: f"{v:.2f}" for k, v in ref_scores[key].items()})
            rec.update({k: f"{v:.2f}" for k, v in model_scores[key].items()})
            writer.writerow(rec)
    print(f"Wrote {args.out_csv} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
