#!/usr/bin/env python3
"""Refresh import paths / CT pick_stats, then enqueue all CSGN/CT chains.

Fixes builder errors from jobs created before stars existed, and enables
pick_stats_exists for cryotransformer imports.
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
LANE = os.environ.get("CRYOSPARC_LANE", "slurm_4.7.0")
MANIFEST = Path(
    "/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/new_job_manifest.json"
)

SKIP_STATUSES = {
    "completed",
    "running",
    "queued",
    "launched",
    "started",
    "waiting",
    "processing",
    "finalizing",
}


def chain_job_order(entry: dict) -> list[tuple[str, str]]:
    """Return (role, uid) parents-before-children."""
    if entry.get("dataset") == "10389" and "A" in entry:
        a, b = entry["A"], entry["B"]
        return [
            ("import", a["import"]),
            ("import", b["import"]),
            ("extract", a["extract"]),
            ("extract", b["extract"]),
            ("class_2D", a["class_2D"]),
            ("class_2D", b["class_2D"]),
            ("select_2D", a["select_2D"]),
            ("select_2D", b["select_2D"]),
            ("abinit", entry["abinit"]),
            ("refine", entry["refine"]),
        ]
    return [
        ("import", entry["import"]),
        ("extract", entry["extract"]),
        ("class_2D", entry["class_2D"]),
        ("select_2D", entry["select_2D"]),
        ("abinit", entry["abinit"]),
        ("refine", entry["refine"]),
    ]


def import_star_path(entry: dict, import_uid: str) -> str:
    if entry.get("dataset") == "10389" and "A" in entry:
        for half in (entry["A"], entry["B"]):
            if half["import"] == import_uid:
                return half["star"]
    return entry["star"]


def fix_import(cli, entry: dict, import_uid: str) -> None:
    status = cli.get_job_status(PROJECT, import_uid)
    if status != "building":
        print(f"  skip fix {import_uid} status={status}")
        return
    star = import_star_path(entry, import_uid)
    if not Path(star).is_file() or Path(star).is_symlink():
        raise FileNotFoundError(f"Star must be a real file: {star}")
    picker = entry["picker"]
    print(f"  refresh path {import_uid} -> {star}")
    # job_set_param returns True when there are NO build errors
    ok = cli.job_set_param(PROJECT, import_uid, "particle_meta_path", star)
    if picker == "cryotransformer":
        print(f"  set pick_stats_exists=True on {import_uid}")
        ok = cli.job_set_param(PROJECT, import_uid, "pick_stats_exists", True) and ok
    if not ok:
        job = cli.get_job(PROJECT, import_uid, "errors_build_params", "errors_build_inputs")
        print(f"  WARNING build errors remain on {import_uid}: {job}")
    else:
        print(f"  fix ok {import_uid}")


def enqueue_one(cli, job_uid: str, interactive: bool = False) -> str:
    status = cli.get_job_status(PROJECT, job_uid)
    if status in SKIP_STATUSES:
        print(f"  skip enqueue {job_uid} status={status}")
        return status
    if status in ("failed", "killed", "error"):
        print(f"  clear {job_uid} (was {status})")
        cli.clear_job(PROJECT, job_uid)
        status = cli.get_job_status(PROJECT, job_uid)
    # Interactive jobs (select_2D) must be queued on master: lane=None, hostname=None
    # enqueue_job(project_uid, job_uid, lane, user_id, ...) — keep positional.
    if interactive:
        cli.enqueue_job(PROJECT, job_uid, None, USER_ID)
    else:
        cli.enqueue_job(PROJECT, job_uid, LANE, USER_ID)
    new_status = cli.get_job_status(PROJECT, job_uid)
    print(f"  enqueue {job_uid}: {status} -> {new_status}" + (" [interactive]" if interactive else ""))
    return new_status


def main() -> None:
    cli = client.CommandClient(host="localhost", port=39102)
    print("project", cli.get_project(PROJECT)["uid"], "lane", LANE)
    manifest = json.loads(MANIFEST.read_text())

    print("\n=== fix imports ===")
    for entry in manifest:
        print(f"-- {entry['picker']} {entry['dataset']}")
        for role, uid in chain_job_order(entry):
            if role == "import":
                fix_import(cli, entry, uid)

    print("\n=== enqueue chains ===")
    for entry in manifest:
        print(f"-- {entry['picker']} {entry['dataset']}")
        for role, uid in chain_job_order(entry):
            enqueue_one(cli, uid, interactive=(role == "select_2D"))

    print("\n=== final statuses ===")
    for entry in manifest:
        for role, uid in chain_job_order(entry):
            st = cli.get_job_status(PROJECT, uid)
            print(f"{entry['picker']}/{entry['dataset']} {role} {uid} {st}")
    print("Done.")


if __name__ == "__main__":
    main()
