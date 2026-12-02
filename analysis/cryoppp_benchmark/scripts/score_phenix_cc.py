#!/usr/bin/env python3
"""Phenix correlations for the already-aligned picker maps.

phenix.map_correlations is not in phenix/1.21.2. This uses the two programs
that command replaced: phenix.get_cc_map_map and phenix.map_model_cc.
Maps must already share the EMD grid (correlations/*.mrc).
"""

from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_map_correlations as fit  # noqa: E402

ROOT = fit.ROOT
REFS = fit.REFS
ALIGNED = ROOT / "correlations"
OUT_DIR = ROOT / "phenix_cc"
CSV_PATH = ROOT / "correlations_phenix.csv"
N_WORKERS = 1

CC_MAP_RE = re.compile(r"Correlation between .*: ([+-]?\d+(?:\.\d+)?)")
CC_FIELD_RE = {
    "cc_mask": re.compile(r"CC_mask\s*:\s*([+-]?\d+(?:\.\d+)?)"),
    "cc_volume": re.compile(r"CC_volume\s*:\s*([+-]?\d+(?:\.\d+)?)"),
    "cc_peaks": re.compile(r"CC_peaks\s*:\s*([+-]?\d+(?:\.\d+)?)"),
    "cc_box": re.compile(r"CC_box\s*:\s*([+-]?\d+(?:\.\d+)?)"),
}


def run(cmd: list[str], cwd: Path) -> str:
    cwd.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    log = cwd / "log.txt"
    log.write_text(proc.stdout + "\n" + proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:2])} failed in {cwd}\n{proc.stderr[-2000:]}")
    return proc.stdout


def lowpass_references(rows: list[dict]) -> dict[tuple[str, str], Path]:
    datasets = {row["EMPIAR"]: row for row in csv.DictReader((ROOT / "dataset_reference.csv").open())}
    needed: dict[tuple[str, str], Path] = {}
    for row in rows:
        key = (row["dataset"], f"{float(row['cutoff_A']):.4f}")
        if key in needed:
            continue
        emd_id = datasets[row["dataset"]]["EMD"]
        out = OUT_DIR / "lowpass" / f"emd_{emd_id}_{key[1]}A.mrc"
        needed[key] = out
        if out.exists():
            continue
        print(f"low-pass EMD-{emd_id} to {key[1]} A", flush=True)
        emd = fit.load_volume(REFS / f"emd_{emd_id}.map")
        lp = fit.lowpass_volume(emd, float(row["cutoff_A"]))
        fit.write_volume(out, lp.data, emd)
    return needed


def model_path(dataset: str) -> Path:
    datasets = {row["EMPIAR"]: row["PDB"] for row in csv.DictReader((ROOT / "dataset_reference.csv").open())}
    pdb = datasets[dataset]
    fitted = REFS / f"{pdb}_fitted.cif"
    return fitted if fitted.exists() else REFS / f"{pdb}.cif"


def parse_record(row: dict, map_out: str, model_out: str) -> dict:
    cutoff = float(row["cutoff_A"])
    map_m = CC_MAP_RE.search(map_out)
    if not map_m:
        raise RuntimeError(f"no map CC for {row['dataset']} {row['picker']}")
    fields = {}
    for name, pattern in CC_FIELD_RE.items():
        match = pattern.search(model_out)
        if not match:
            raise RuntimeError(f"no {name} for {row['dataset']} {row['picker']}")
        fields[name] = float(match.group(1))
    return {
        "dataset": row["dataset"],
        "picker": row["picker"],
        "job": row["job"],
        "hand": row["hand"],
        "cutoff_A": f"{cutoff:.4f}",
        "phenix_cc_map": f"{float(map_m.group(1)):.4f}",
        "phenix_cc_mask": f"{fields['cc_mask']:.4f}",
        "phenix_cc_volume": f"{fields['cc_volume']:.4f}",
        "phenix_cc_peaks": f"{fields['cc_peaks']:.4f}",
        "phenix_cc_box": f"{fields['cc_box']:.4f}",
    }


def score_one(row: dict, ref_map: Path) -> dict:
    dataset = row["dataset"]
    picker = row["picker"]
    job = row["job"]
    cutoff = float(row["cutoff_A"])
    aligned = ALIGNED / f"{dataset}_{picker}_J{job}.mrc"
    work = OUT_DIR / "jobs" / f"{dataset}_{picker}_J{job}"
    map_log = work / "map_map" / "log.txt"
    model_log = work / "map_model" / "log.txt"
    if map_log.exists() and model_log.exists():
        try:
            return parse_record(row, map_log.read_text(), model_log.read_text())
        except RuntimeError:
            pass
    map_out = run(
        ["phenix.get_cc_map_map", str(ref_map), str(aligned)],
        work / "map_map",
    )
    map_m = CC_MAP_RE.search(map_out)
    if not map_m:
        raise RuntimeError(f"no map CC for {aligned}")
    model_out = run(
        [
            "phenix.map_model_cc",
            str(model_path(dataset)),
            str(aligned),
            f"resolution={cutoff}",
            "scattering_table=electron",
            "ignore_symmetry_conflicts=True",
            "compute.cc_per_chain=False",
            "compute.cc_per_residue=False",
            "compute.fsc=False",
        ],
        work / "map_model",
    )
    fields = {}
    for name, pattern in CC_FIELD_RE.items():
        match = pattern.search(model_out)
        if not match:
            raise RuntimeError(f"no {name} for {aligned}")
        fields[name] = float(match.group(1))
    return {
        "dataset": dataset,
        "picker": picker,
        "job": job,
        "hand": row["hand"],
        "cutoff_A": f"{cutoff:.4f}",
        "phenix_cc_map": f"{float(map_m.group(1)):.4f}",
        "phenix_cc_mask": f"{fields['cc_mask']:.4f}",
        "phenix_cc_volume": f"{fields['cc_volume']:.4f}",
        "phenix_cc_peaks": f"{fields['cc_peaks']:.4f}",
        "phenix_cc_box": f"{fields['cc_box']:.4f}",
    }


def main() -> None:
    import argparse

    global ALIGNED, OUT_DIR, CSV_PATH
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=ROOT / "correlations.csv")
    parser.add_argument("--aligned", type=Path, default=ALIGNED)
    parser.add_argument("--out-csv", type=Path, default=CSV_PATH)
    parser.add_argument("--work-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()
    ALIGNED = args.aligned
    OUT_DIR = args.work_dir
    CSV_PATH = args.out_csv
    if not shutil_which("phenix.get_cc_map_map") or not shutil_which("phenix.map_model_cc"):
        raise SystemExit("Load the phenix module before running this script.")
    rows = list(csv.DictReader(args.csv.open()))
    refs = lowpass_references(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "dataset",
        "picker",
        "job",
        "hand",
        "cutoff_A",
        "phenix_cc_map",
        "phenix_cc_mask",
        "phenix_cc_volume",
        "phenix_cc_peaks",
        "phenix_cc_box",
    ]
    results = []
    with ThreadPoolExecutor(max_workers=N_WORKERS) as pool:
        futures = {}
        for row in rows:
            key = (row["dataset"], f"{float(row['cutoff_A']):.4f}")
            fut = pool.submit(score_one, row, refs[key])
            futures[fut] = row
        for fut in as_completed(futures):
            row = futures[fut]
            rec = fut.result()
            results.append(rec)
            print(
                f"{rec['dataset']} {rec['picker']} J{rec['job']}: "
                f"map {rec['phenix_cc_map']}  mask {rec['phenix_cc_mask']}",
                flush=True,
            )
    order = {(row["dataset"], row["picker"], row["job"]): i for i, row in enumerate(rows)}
    results.sort(key=lambda rec: order[(rec["dataset"], rec["picker"], rec["job"])])
    with CSV_PATH.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)
    print(f"Wrote {CSV_PATH} ({len(results)} rows)")


def shutil_which(name: str) -> str | None:
    from shutil import which
    return which(name)


if __name__ == "__main__":
    main()
