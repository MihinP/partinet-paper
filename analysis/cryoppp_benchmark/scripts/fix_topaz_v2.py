#!/usr/bin/env python3
"""Re-run every <ds>_v2 Topaz tree with extract flip_y = False and output_f16 = True
(the fix the user applied by hand to 10081_v2 J1071; flipped Topaz extracts gave NaN
density in ab initio). Also re-queues the 10389 refines that hit Slurm OOM at 24 GB.

Per Topaz tree: kill/clear the 12 downstream jobs (seeds are params, so they are kept),
clear the extract, set flip_y False + output_f16 True, enqueue extract + downstream.
10389 GPU jobs get mem_gb_override 64 (512 px box). Run via scripts/run_on_master.sh.
Args: [dry]  print what would be done.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P28"
USER_ID = "681c3d9de49e4ae943ecef50"
LANE = os.environ.get("CRYOSPARC_LANE", "slurm_4.7.0")
ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}
BIG_MEM = {"10389": "64"}
OOM_FAILED = ["J1120", "J1125", "J1129", "J1185", "J1188", "J1193"]   # 10389 refines, OOM at 24 GB
DRY = "dry" in sys.argv[1:]


def as_list(x):
    return x if isinstance(x, list) else [x]


def reset(cli, uid):
    st = cli.get_job_status(PROJECT, uid)
    if DRY:
        return st
    if st == "queued":          # waits for its (re-run) inputs; leave it
        return st
    if st in ACTIVE:
        cli.kill_job(PROJECT, uid)
    if st != "building":
        cli.clear_job(PROJECT, uid)
    return st


def enqueue(cli, uid):
    if DRY:
        return "dry"
    st = cli.get_job_status(PROJECT, uid)
    if st in ACTIVE or st == "completed":
        return st
    cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
    return cli.get_job_status(PROJECT, uid)


def main() -> None:
    cli = client.CommandClient(host="localhost", port=39102)
    for ds in DATASETS:
        t = json.loads((ROOT / f"{ds}_v2_manifest.json").read_text())["pickers"]["topaz"]
        exs = as_list(t["extract"])
        down = [u for rep in t["replicates"].values() for u in rep.values()]
        for u in down:
            print(f"{ds} topaz downstream {u}: was {reset(cli, u)}")
        for e in exs:
            doc = cli.get_job(PROJECT, e, "params_spec", "status")
            p = {k: v.get("value") for k, v in doc["params_spec"].items()}
            fixed = p.get("flip_y") is False or "flip_y" not in p
            if fixed and p.get("output_f16") is True:
                print(f"{ds} topaz extract {e}: already flip off + f16, {doc['status']} (kept) "
                      f"-> {enqueue(cli, e)}")
            else:
                print(f"{ds} topaz extract {e}: was {reset(cli, e)} params {p}")
                if not DRY:
                    cli.job_set_param(PROJECT, e, "flip_y", False)
                    cli.job_set_param(PROJECT, e, "output_f16", True)
                    print(f"   now {cli.get_job(PROJECT, e, 'params_spec')['params_spec']}")
                    print(f"   enqueue -> {enqueue(cli, e)}")
        for u in down:
            if ds in BIG_MEM and not DRY:
                cli.set_cluster_job_custom_vars(PROJECT, u, {"mem_gb_override": BIG_MEM[ds]})
            print(f"{ds} topaz downstream {u}: enqueue -> {enqueue(cli, u)}")
    for u in OOM_FAILED:
        st = reset(cli, u)
        if not DRY:
            cli.set_cluster_job_custom_vars(PROJECT, u, {"mem_gb_override": BIG_MEM["10389"]})
        print(f"10389 OOM refine {u}: was {st}, mem 64 GB, enqueue -> {enqueue(cli, u)}")


if __name__ == "__main__":
    main()
