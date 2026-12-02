#!/usr/bin/env python3
"""Check / requeue the micrograph imports and CTF jobs the picker chains hang off.

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh).
  check    print live status of the import_micrographs and patch CTF jobs
  requeue  clear + enqueue any of those jobs that are not completed
           (imports first, then CTF)
"""
from __future__ import annotations

import os
import sys

assert os.environ.get("CRYOSPARC_LICENSE_ID"), "export CRYOSPARC_LICENSE_ID first"
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P28"
USER_ID = "681c3d9de49e4ae943ecef50"
LANE = os.environ.get("CRYOSPARC_LANE", "slurm_4.7.0")

# dataset -> (import_micrographs, patch CTF)
PREREQS = {
    "10017": ("J3", "J4"),
    "10081": ("J96", "J97"),
    "10093": ("J119", "J120"),
    "10345": ("J140", "J141"),
    "10389A": ("J191", "J192"),
    "10389B": ("J165", "J166"),
    "10532": ("J235", "J236"),
    "11056": ("J257", "J258"),
}
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}


def requeue(cli, uid: str) -> None:
    status = cli.get_job_status(PROJECT, uid)
    if status == "completed" or status in ACTIVE:
        print(f"  {uid}: {status}, leave")
        return
    if status != "building":
        cli.clear_job(PROJECT, uid)
    cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
    print(f"  {uid}: {status} -> {cli.get_job_status(PROJECT, uid)}")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    cli = client.CommandClient(host="localhost", port=39102)
    proj = cli.get_project(PROJECT)
    print("project", proj["uid"], proj.get("title"), "mode", mode, "lane", LANE)
    for ds, (imp, ctf) in PREREQS.items():
        print(f"{ds:7} import {imp}={cli.get_job_status(PROJECT, imp)}  ctf {ctf}={cli.get_job_status(PROJECT, ctf)}")
    if mode == "requeue":
        print("=== requeue imports ===")
        for imp, _ in PREREQS.values():
            requeue(cli, imp)
        print("=== requeue CTF ===")
        for _, ctf in PREREQS.values():
            requeue(cli, ctf)


if __name__ == "__main__":
    main()
