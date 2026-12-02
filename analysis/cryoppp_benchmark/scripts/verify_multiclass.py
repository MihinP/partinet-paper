#!/usr/bin/env python3
"""Check every multi-class chain + ResLog against the hand-built W1 template (J470-J473, J477).

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh).
"""
import json
import os
import sys
from pathlib import Path

assert os.environ.get("CRYOSPARC_LICENSE_ID")
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P28"
MANIFEST = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/multiclass_reslog_manifest.json")
cli = client.CommandClient(host="localhost", port=39102)


def inputs(uid):
    job = cli.get_job(PROJECT, uid, "input_slot_groups", "params_spec", "job_type", "workspace_uids")
    conns = {g["name"]: sorted(f"{c['job_uid']}.{c['group_name']}" for c in g.get("connections") or [])
             for g in job.get("input_slot_groups") or []}
    params = {k: v.get("value") for k, v in (job.get("params_spec") or {}).items()}
    return job["job_type"], job["workspace_uids"], {k: v for k, v in conns.items() if v}, params


def shape(uid, mapping):
    """Inputs with job UIDs replaced by role names, for template comparison."""
    t, ws, conns, params = inputs(uid)
    norm = {k: sorted(mapping.get(s.split(".")[0], "X") + "." + s.split(".", 1)[1] for s in v)
            for k, v in conns.items()}
    return t, norm, params


m = json.loads(MANIFEST.read_text())
bad = []
ref = m["10017_cryolo"]


def roles(e):
    r = {e[k]: k for k in ("abinit", "hetero", "refine_class0", "refine_class1")}
    r.update({x: "extract" for x in e["extracts"]})
    r[e["refine_2D"]] = "refine_2D"
    return r


tmpl = {k: shape(ref[k], roles(ref)) for k in ("abinit", "hetero", "refine_class0", "refine_class1", "reslog_2D")}
for key, e in m.items():
    for k in tmpl:
        got = shape(e[k], roles(e))
        want = tmpl[k]
        if e["dataset"] == "10389" and k == "abinit":
            want = (want[0], {"particles": ["extract.particles", "extract.particles"]}, want[2])
        if got != want:
            bad.append((key, k, e[k], got, want))
    ws = {inputs(e[k])[1][0] for k in tmpl}
    if ws != {e["workspace"]}:
        bad.append((key, "workspace", ws))
print(f"checked {len(m)} chains x {len(tmpl)} jobs against template")
for b in bad:
    print("MISMATCH", b)
print("BAD", len(bad))
