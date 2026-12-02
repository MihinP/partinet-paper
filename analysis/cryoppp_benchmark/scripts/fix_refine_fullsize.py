#!/usr/bin/env python3
"""Re-run the binned CryoSegNet / CryoTransformer 2D-route refines on full-size particles.

The crYOLO/Topaz/PartiNet refines override the particle `blob` slot with the full-size
extract (e.g. J126: blob <- J122.particles.blob), while 2D class + ab initio use the binned
`particles_small`. build_picker_chains.py missed that override, so the CSGN/CT refines
reconstructed the 64 px binned images. 10389 (W5) is unbinned and is left alone.

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh):
  check   show each refine's current blob source and status
  apply   clear ResLog + refine, connect blob <- <extract>.particles.blob, check
  queue   enqueue the refines, then their ResLogs
Select 2D / ab initio are untouched.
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
ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}


def targets():
    """(label, refine, extract, reslog) for every binned CSGN/CT chain."""
    mc = json.loads((ROOT / "multiclass_reslog_manifest.json").read_text())
    out = []
    for e in json.loads((ROOT / "new_job_manifest.json").read_text()):
        if "A" in e:  # 10389, unbinned
            continue
        key = f"{e['dataset']}_{e['picker']}"
        out.append((key, e["refine"], e["extract"], mc[key]["reslog_2D"]))
    return out


def blob_source(cli, refine):
    job = cli.get_job(PROJECT, refine, "input_slot_groups")
    for g in job.get("input_slot_groups") or []:
        if g["name"] != "particles":
            continue
        for c in g.get("connections") or []:
            for s in c.get("slots") or []:
                if s.get("slot_name") == "blob":
                    return f"{s.get('job_uid')}.{s.get('group_name')}.{s.get('result_name')}"
    return None


def clear(cli, uid):
    st = cli.get_job_status(PROJECT, uid)
    if st in ACTIVE:
        if st == "queued":
            cli.clear_job(PROJECT, uid)
        else:
            cli.kill_job(PROJECT, uid)
            cli.clear_job(PROJECT, uid)
    elif st != "building":
        cli.clear_job(PROJECT, uid)
    return f"{uid}: {st} -> {cli.get_job_status(PROJECT, uid)}"


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    cli = client.CommandClient(host="localhost", port=39102)
    print("project", cli.get_project(PROJECT)["uid"], "mode", mode)
    for key, refine, extract, reslog in targets():
        if mode == "apply":
            print(f"-- {key}")
            print("  clear", clear(cli, reslog))
            print("  clear", clear(cli, refine))
            ok = cli.job_connect_result(PROJECT, f"{extract}.particles.blob", f"{refine}.particles.0.blob")
            print(f"  connect {extract}.particles.blob -> {refine}.particles.0.blob ok={ok}")
        elif mode == "queue":
            for uid in (refine, reslog):
                st = cli.get_job_status(PROJECT, uid)
                if st == "building":
                    cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
                print(f"  enqueue {uid}: {st} -> {cli.get_job_status(PROJECT, uid)}")
        want = f"{extract}.particles.blob"
        got = blob_source(cli, refine)
        print(f"{key:26} refine {refine} [{cli.get_job_status(PROJECT, refine)}] blob<-{got} "
              f"{'OK' if got == want else 'NEEDS ' + want} | reslog {reslog} [{cli.get_job_status(PROJECT, reslog)}]")


if __name__ == "__main__":
    main()
