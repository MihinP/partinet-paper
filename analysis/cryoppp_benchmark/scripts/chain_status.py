#!/usr/bin/env python3
"""One-line-per-job live status of the CryoSegNet / CryoTransformer chains in P28.

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh).
Prints "<picker>/<dataset> <role> <uid> <status>" for every job in new_job_manifest.json.
"""
import json
import os
import sys
from pathlib import Path

assert os.environ.get("CRYOSPARC_LICENSE_ID"), "export CRYOSPARC_LICENSE_ID first"
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

PROJECT = "P28"
MANIFEST = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/new_job_manifest.json")
ROLES = ("import", "extract", "class_2D", "select_2D")

cli = client.CommandClient(host="localhost", port=39102)
for entry in json.loads(MANIFEST.read_text()):
    label = f"{entry['picker']}/{entry['dataset']}"
    halves = [("A", entry["A"]), ("B", entry["B"])] if "A" in entry else [("", entry)]
    for tag, half in halves:
        for role in ROLES:
            uid = half[role]
            print(f"{label}{tag} {role} {uid} {cli.get_job_status(PROJECT, uid)}")
    for role in ("abinit", "refine"):
        print(f"{label} {role} {entry[role]} {cli.get_job_status(PROJECT, entry[role])}")
