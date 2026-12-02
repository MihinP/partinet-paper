#!/usr/bin/env python3
"""Write OUTDIR/timings.json from stages.jsonl, env vars, and PartiNet log lines."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path


def read_text(path: Path) -> str:
    try:
        return path.read_text(errors="ignore")
    except OSError:
        return ""


def main() -> None:
    outdir = Path(os.environ["OUTDIR"])
    n_mics = int(os.environ.get("N_MICS", "0") or 0)
    stages = []
    stages_path = outdir / "stages.jsonl"
    if stages_path.exists():
        for line in stages_path.read_text().splitlines():
            line = line.strip()
            if line:
                stages.append(json.loads(line))

    wall = sum(float(s.get("wall_seconds") or 0) for s in stages)
    rec = {
        "experiment": os.environ.get("EXPERIMENT"),
        "method": os.environ.get("METHOD"),
        "stage": os.environ.get("STAGE"),
        "gpus": int(os.environ.get("NGPU", "0") or 0),
        "cpus": int(os.environ.get("NCPU", "0") or 0),
        "n_micrographs": n_mics,
        "n_items": int(os.environ.get("N_ITEMS", str(n_mics)) or n_mics),
        "wall_seconds": round(wall, 3),
        "micrographs_per_second": round(n_mics / wall, 4) if wall > 0 and n_mics else None,
        "items_per_second": None,
        "stages": stages,
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "hostname": os.environ.get("SLURMD_NODENAME")
        or os.environ.get("HOSTNAME")
        or os.uname().nodename,
        "source": os.environ.get("SOURCE_USED") or os.environ.get("SOURCE"),
        "weight": os.environ.get("WEIGHT_USED"),
        "device": os.environ.get("DEVICE_USED"),
    }
    n_items = rec["n_items"]
    if wall > 0 and n_items:
        rec["items_per_second"] = round(n_items / wall, 4)

    text = read_text(outdir / "run.log")
    for extra in outdir.rglob("*.log"):
        if extra.name == "run.log":
            continue
        text += "\n" + read_text(extra)

    m = re.search(r"Average processing rate:\s*([0-9.]+)\s*micrographs/s", text)
    if m:
        rec["partinet_log_rate"] = float(m.group(1))
    m = re.search(
        r"Dataset complete:\s*([0-9]+)\s*micrographs processed in\s*([0-9.]+)\s*s",
        text,
    )
    if m:
        rec["partinet_log_n"] = int(m.group(1))
        rec["partinet_log_seconds"] = float(m.group(2))

    dest = outdir / "timings.json"
    dest.write_text(json.dumps(rec, indent=2) + "\n")
    print(f"wrote {dest}")


if __name__ == "__main__":
    main()
