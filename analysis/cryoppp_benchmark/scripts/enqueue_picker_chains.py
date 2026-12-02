#!/usr/bin/env python3
"""Enqueue all cryosegnet / cryotransformer chains in dependency order (no clear).

Must run inside the CryoSPARC master Apptainer (see CRYOSPARC_API_HANDOVER.md).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

assert os.environ.get("CRYOSPARC_LICENSE_ID"), "export CRYOSPARC_LICENSE_ID first"
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P28"
USER_ID = "681c3d9de49e4ae943ecef50"
# Default OOD/WEHI cluster lane for CS 4.7 (override with CRYOSPARC_LANE).
LANE = os.environ.get("CRYOSPARC_LANE", "slurm_4.7.0")
MANIFEST = Path(
    "/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/new_job_manifest.json"
)


def chain_job_order(entry: dict) -> list[str]:
    """Parents before children."""
    if entry.get("dataset") == "10389" and "A" in entry:
        a, b = entry["A"], entry["B"]
        return [
            a["import"],
            b["import"],
            a["extract"],
            b["extract"],
            a["class_2D"],
            b["class_2D"],
            a["select_2D"],
            b["select_2D"],
            entry["abinit"],
            entry["refine"],
        ]
    return [
        entry["import"],
        entry["extract"],
        entry["class_2D"],
        entry["select_2D"],
        entry["abinit"],
        entry["refine"],
    ]


def enqueue_one(cli, job_uid: str) -> str:
    status = cli.get_job_status(PROJECT, job_uid)
    if status in ("completed", "running", "queued", "launched", "started", "waiting"):
        print(f"  skip {job_uid} status={status}")
        return status
    if status not in ("building", "idle"):
        # clear only if failed/killed so it can be requeued
        if status in ("failed", "killed", "error"):
            print(f"  clear {job_uid} (was {status})")
            cli.clear_job(PROJECT, job_uid)
            status = cli.get_job_status(PROJECT, job_uid)
    # enqueue_job(project_uid, job_uid, lane, user_id) — positional only
    cli.enqueue_job(PROJECT, job_uid, LANE, USER_ID)
    new_status = cli.get_job_status(PROJECT, job_uid)
    print(f"  enqueue {job_uid}: {status} -> {new_status}")
    return new_status


def discover_lane(cli) -> str:
    lane = LANE
    # Prefer a lane that exists on this instance if we can list targets.
    fn = getattr(cli, "get_scheduler_targets", None)
    if fn is None:
        return lane
    try:
        targets = fn() or []
    except Exception:
        return lane
    names = []
    for t in targets:
        if isinstance(t, dict):
            names.append(t.get("name") or t.get("lane") or t.get("target"))
        elif isinstance(t, str):
            names.append(t)
    names = [n for n in names if n]
    print("scheduler targets:", names)
    if lane in names:
        return lane
    for candidate in ("slurm_4.7.0", "default", "cluster"):
        if candidate in names:
            return candidate
    return names[0] if names else lane


def main() -> None:
    global LANE
    cli = client.CommandClient(host="localhost", port=39102)
    print("project", cli.get_project(PROJECT)["uid"])
    LANE = discover_lane(cli)
    print("using lane", LANE)

    manifest = json.loads(MANIFEST.read_text())
    queued = []
    for entry in manifest:
        picker, ds = entry["picker"], entry["dataset"]
        print(f"\n=== {picker} {ds} ===")
        for juid in chain_job_order(entry):
            st = enqueue_one(cli, juid)
            queued.append((juid, st, picker, ds))

    print("\n=== summary ===")
    for juid, st, picker, ds in queued:
        print(f"{picker}/{ds} {juid} {st}")
    print("Done.")


if __name__ == "__main__":
    main()
