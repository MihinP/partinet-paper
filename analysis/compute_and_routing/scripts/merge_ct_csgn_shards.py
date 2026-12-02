#!/usr/bin/env python3
"""Merge CryoTransformer / CryoSegNet outputs from sharded runs into one result per tool.

Use when a dataset was split into shards (one 1-GPU job per shard per tool) to stay under the
48 h gpuq limit. Each shard is a run of submit_ct_csgn_dataset.sh with its own OUT_ROOT.

  python3 scripts/merge_ct_csgn_shards.py --out-root <dataset_dir> --label <name> <shard_out_root> ...

Writes, per tool, <out-root>/<tool>/gpu1/:
  <label>.star     header from the first shard, then every shard's particle rows
  timings.json     wall_seconds summed over shards (= 1-GPU time), micrographs/s from the sum
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

TOOLS = {
    "cryotransformer": "predictions/*/*_star_file.star",
    "cryosegnet": "star_files/*.star",
}


def split_star(path: Path) -> tuple[list[str], list[str]]:
    header, rows = [], []
    for line in path.read_text().splitlines():
        first = line.split()[0] if line.split() else ""
        (rows if first.endswith(".mrc") else header).append(line)
    return header, rows


def merge_tool(tool: str, pattern: str, shards: list[Path], out_root: Path, label: str) -> None:
    header: list[str] | None = None
    rows: list[str] = []
    timings = []
    for shard in shards:
        run = shard / tool / "gpu1"
        stars = sorted(glob.glob(str(run / pattern)))
        if len(stars) != 1:
            sys.exit(f"{run}: expected exactly 1 star file matching {pattern}, found {len(stars)}")
        h, r = split_star(Path(stars[0]))
        header = header or h
        rows += r
        t = json.loads((run / "timings.json").read_text())
        if any(s.get("rc") != 0 for s in t["stages"]):
            sys.exit(f"{run}: a stage has non-zero rc")
        timings.append(t)

    dest = out_root / tool / "gpu1"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / f"{label}.star").write_text("\n".join(header + rows) + "\n")

    n = sum(t["n_micrographs"] for t in timings)
    wall = sum(t["wall_seconds"] for t in timings)
    rec = {
        "experiment": label,
        "method": tool,
        "stage": "detect",
        "gpus": 1,
        "cpus": timings[0]["cpus"],
        "n_micrographs": n,
        "wall_seconds": round(wall, 3),
        "micrographs_per_second": round(n / wall, 4) if wall else None,
        "seconds_per_micrograph": round(wall / n, 3) if n else None,
        "n_particles": len(rows),
        "n_micrographs_with_picks": len({r.split()[0] for r in rows}),
        "shards": [
            {k: t.get(k) for k in ("experiment", "n_micrographs", "wall_seconds", "slurm_job_id", "hostname", "source")}
            for t in timings
        ],
    }
    (dest / "timings.json").write_text(json.dumps(rec, indent=2) + "\n")
    print(f"{tool}: {n} micrographs, {len(rows)} particles, {wall:.0f} s summed -> {dest}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-root", type=Path, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("shards", type=Path, nargs="+")
    args = ap.parse_args()
    for tool, pattern in TOOLS.items():
        merge_tool(tool, pattern, args.shards, args.out_root, args.label)


if __name__ == "__main__":
    main()
