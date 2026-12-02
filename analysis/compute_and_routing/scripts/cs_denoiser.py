#!/usr/bin/env python3
"""exp7 CryoSPARC Micrograph Denoiser for P23 (EMPIAR-10676). Runs inside the live master container:

    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/cs_denoiser.py show J83     # read-only job summary
    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/cs_denoiser.py make        # copy J83 into W3 on the J100 exposures
    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/cs_denoiser.py jobstatus denoise   # "STATUS <key> <uid> <status>"

The purged J83 (denoiser on the original J2/J4 micrographs) is the template: its job type and every
parameter it set are copied. Inputs come from the exp6 W3 jobs (J99 motion, J100 CTF). The UID is kept in
exp7_cross_denoise/cs_manifest.json, and a rerun reuses it. Add --no-enqueue to create the job without queueing it.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

assert os.environ.get("CRYOSPARC_LICENSE_ID"), "export CRYOSPARC_LICENSE_ID first"
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P23"
USER_ID = "681c3d9de49e4ae943ecef50"
LANE = os.environ.get("CRYOSPARC_LANE", "slurm_4.7.0")
CLUSTER_VARS = {"gpu_type": os.environ.get("CRYOSPARC_GPU_TYPE", "A30"), "mem_gb_override": "100"}
TEMPLATE = "J83"
ABLATION = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
EXP6_MANIFEST = ABLATION / "exp6_conf_sweep" / "cs_manifest.json"
MANIFEST = ABLATION / "exp7_cross_denoise" / "cs_manifest.json"


def as_uid(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        return result["uid"]
    raise TypeError(f"unexpected return {result!r}")


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"project": PROJECT, "jobs": {}}


def save_manifest(m: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=2) + "\n")


def set_params(job: dict) -> dict:
    """Parameters the template set explicitly (values that differ from the defaults)."""
    return {k: v["value"] for k, v in (job.get("params_spec") or {}).items() if "value" in v}


def show(cli, uid: str) -> None:
    job = cli.get_job(PROJECT, uid)
    print(json.dumps({
        "uid": uid,
        "job_type": job.get("job_type"),
        "status": job.get("status"),
        "title": job.get("title"),
        "params": set_params(job),
        "inputs": [
            {"name": g.get("name"), "type": g.get("type"),
             "connections": [(c.get("job_uid"), c.get("group_name")) for c in g.get("connections") or []]}
            for g in job.get("input_slot_groups") or []
        ],
        "outputs": [(g.get("name"), g.get("num_items")) for g in job.get("output_result_groups") or []],
        "cluster_job_custom_vars": job.get("cluster_job_custom_vars"),
    }, indent=2, default=str))


def make(cli, m: dict, do_enqueue: bool) -> None:
    exp6 = json.loads(EXP6_MANIFEST.read_text())
    ctf = exp6["jobs"]["ctf"]
    if cli.get_job_status(PROJECT, ctf) != "completed":
        raise SystemExit(f"{ctf} (exp6 CTF) is not completed")
    tmpl = cli.get_job(PROJECT, TEMPLATE)
    connected = [g.get("name") for g in tmpl.get("input_slot_groups") or [] if g.get("connections")]
    if connected != ["exposures"]:
        raise SystemExit(f"{TEMPLATE} connected inputs are {connected}; expected only 'exposures'")
    if "denoise" in m["jobs"]:
        uid = m["jobs"]["denoise"]
        print(f"reuse {uid} status={cli.get_job_status(PROJECT, uid)}")
    else:
        params = set_params(tmpl)
        uid = as_uid(cli.make_job(
            tmpl["job_type"], PROJECT, exp6["workspace"], USER_ID, None, "exp7 micrograph denoiser", "",
            params, {"exposures": f"{ctf}.exposures"}, False, None, True,
        ))
        m["jobs"]["denoise"] = uid
        m["template"] = TEMPLATE
        m["params"] = params
        m["project_dir"] = cli.get_project(PROJECT)["project_dir"]
        save_manifest(m)
        print(f"created {uid} ({tmpl['job_type']}) from {TEMPLATE} params={params}")
    if do_enqueue:
        status = cli.get_job_status(PROJECT, uid)
        if status != "building":
            print(f"skip enqueue {uid}: status={status}")
            return
        cli.set_cluster_job_custom_vars(PROJECT, uid, CLUSTER_VARS)
        cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
        print(f"enqueued {uid} -> {cli.get_job_status(PROJECT, uid)}")


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] not in {"show", "make", "jobstatus"}:
        raise SystemExit(__doc__)
    cli = client.CommandClient(host="localhost", port=39102)
    if args[0] == "show":
        for uid in args[1:]:
            show(cli, uid)
        return
    m = load_manifest()
    if args[0] == "jobstatus":  # read-only; never writes the manifest
        for key in args[1:]:
            uid = m["jobs"].get(key)
            print(f"STATUS {key} {uid} {cli.get_job_status(PROJECT, uid) if uid else 'missing'}")
        return
    make(cli, m, "--no-enqueue" not in args)


if __name__ == "__main__":
    main()
