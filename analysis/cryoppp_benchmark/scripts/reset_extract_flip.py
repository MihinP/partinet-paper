#!/usr/bin/env python3
"""Turn off flip_y on the CryoSegNet / CryoTransformer extract jobs and reset their chains.

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh).
  check   print flip_y on every extract and the status of every downstream job
  apply   kill active downstream jobs, clear refine -> abinit -> select -> 2D -> extract
          (children first), set flip_y=False on each extract. Does NOT enqueue:
          run fix_and_enqueue_chains.py afterwards.
Imports are left untouched (completed, picks unchanged).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

assert os.environ.get("CRYOSPARC_LICENSE_ID"), "export CRYOSPARC_LICENSE_ID first"
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P28"
MANIFEST = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/new_job_manifest.json")
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}


def halves(entry):
    return [entry["A"], entry["B"]] if "A" in entry else [entry]


def chain_jobs(entry):
    """(extracts, downstream jobs ordered children-first)."""
    hs = halves(entry)
    extracts = [h["extract"] for h in hs]
    down = [entry["refine"], entry["abinit"]]
    down += [h["select_2D"] for h in hs] + [h["class_2D"] for h in hs]
    return extracts, down


def flip_value(cli, uid):
    job = cli.get_job(PROJECT, uid, "params_spec")
    return (job.get("params_spec") or {}).get("flip_y", {}).get("value")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    cli = client.CommandClient(host="localhost", port=39102)
    print("project", cli.get_project(PROJECT)["uid"], "mode", mode)
    manifest = json.loads(MANIFEST.read_text())

    for entry in manifest:
        extracts, down = chain_jobs(entry)
        label = f"{entry['picker']}/{entry['dataset']}"
        ex = ", ".join(f"{u} flip_y={flip_value(cli, u)} {cli.get_job_status(PROJECT, u)}" for u in extracts)
        dn = ", ".join(f"{u}={cli.get_job_status(PROJECT, u)}" for u in down)
        print(f"{label}: extract [{ex}] | downstream [{dn}]")

    if mode != "apply":
        return

    print("\n=== kill active jobs (children first) ===")
    for entry in manifest:
        extracts, down = chain_jobs(entry)
        for uid in down + extracts:
            st = cli.get_job_status(PROJECT, uid)
            if st == "queued":
                # queued jobs cannot be killed; clearing dequeues them
                cli.clear_job(PROJECT, uid)
                print(f"  dequeue/clear {uid} ({st}) -> {cli.get_job_status(PROJECT, uid)}")
            elif st in ACTIVE:
                cli.kill_job(PROJECT, uid)
                print(f"  kill {uid} ({st})")
    time.sleep(10)

    print("\n=== clear (children first) and set flip_y=False ===")
    for entry in manifest:
        extracts, down = chain_jobs(entry)
        for uid in down + extracts:
            st = cli.get_job_status(PROJECT, uid)
            if st != "building":
                cli.clear_job(PROJECT, uid)
            print(f"  clear {uid}: {st} -> {cli.get_job_status(PROJECT, uid)}")
        for uid in extracts:
            ok = cli.job_set_param(PROJECT, uid, "flip_y", False)
            print(f"  {uid} flip_y -> {flip_value(cli, uid)} (no build errors={ok})")

    print("\n=== after ===")
    for entry in manifest:
        extracts, down = chain_jobs(entry)
        print(f"{entry['picker']}/{entry['dataset']}: "
              + ", ".join(f"{u} flip_y={flip_value(cli, u)}" for u in extracts)
              + " | " + ", ".join(f"{u}={cli.get_job_status(PROJECT, u)}" for u in down + extracts))


if __name__ == "__main__":
    main()
