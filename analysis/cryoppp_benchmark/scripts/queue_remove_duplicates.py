#!/usr/bin/env python3
"""Enqueue cleared extracts, then Remove Duplicate Particles after each refinement.

Run inside the CryoSPARC master Apptainer. Phases:
  phase1  enqueue the 17 building extracts and queue remove-duplicates
          for refinements whose extracts still have data (skip J38/J467)
  status  print live status of the 17 extracts
  phase2  once extracts are completed, queue the remaining remove-duplicates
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
    "/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/remove_duplicates_manifest.json"
)

# Already building; do not clear. Particle locations live here.
EXTRACTS = [
    "J53", "J107", "J122", "J152", "J246", "J269",
    "J99", "J129", "J143", "J239", "J262",
    "J310", "J316", "J322", "J328", "J334", "J340",
]

# remove-duplicates can be queued now (extract data still on disk). Skip J38.
READY = [
    ("10389", "cryolo", "W5", "J369"),
    ("10389", "topaz", "W5", "J230"),
    ("10389", "partinet", "W5", "J353"),
    ("10017", "cryosegnet", "W1", "J379"),
    ("10081", "cryosegnet", "W2", "J385"),
    ("10093", "cryosegnet", "W3", "J391"),
    ("10345", "cryosegnet", "W4", "J397"),
    ("10532", "cryosegnet", "W6", "J403"),
    ("11056", "cryosegnet", "W7", "J409"),
    ("10389", "cryosegnet", "W5", "J419"),
    ("10017", "cryotransformer", "W1", "J425"),
    ("10081", "cryotransformer", "W2", "J431"),
    ("10093", "cryotransformer", "W3", "J437"),
    ("10345", "cryotransformer", "W4", "J443"),
    ("10532", "cryotransformer", "W6", "J449"),
    ("11056", "cryotransformer", "W7", "J455"),
    ("10389", "cryotransformer", "W5", "J465"),
]

# Queued only after EXTRACTS complete.
DEFERRED = [
    ("10017", "topaz", "W1", "J66"),
    ("10017", "partinet", "W1", "J345"),
    ("10081", "cryolo", "W2", "J103"),
    ("10081", "topaz", "W2", "J111"),
    ("10081", "partinet", "W2", "J320"),
    ("10093", "cryolo", "W3", "J133"),
    ("10093", "topaz", "W3", "J126"),
    ("10093", "partinet", "W3", "J326"),
    ("10345", "cryolo", "W4", "J147"),
    ("10345", "topaz", "W4", "J156"),
    ("10345", "partinet", "W4", "J332"),
    ("10532", "cryolo", "W6", "J243"),
    ("10532", "topaz", "W6", "J250"),
    ("10532", "partinet", "W6", "J338"),
    ("11056", "cryolo", "W7", "J266"),
    ("11056", "topaz", "W7", "J273"),
    ("11056", "partinet", "W7", "J344"),
]

SKIP_ENQUEUE = {
    "completed", "running", "queued", "launched", "started", "waiting", "processing", "finalizing",
}


def job_uid(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        return result["uid"]
    raise TypeError(repr(result))


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text())
    return {"extracts": EXTRACTS, "ready": [], "deferred": [], "skipped": ["J38"]}


def save_manifest(data: dict) -> None:
    MANIFEST.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Wrote {MANIFEST}")


def index_titles() -> dict:
    proj = Path(
        "/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/"
        "CS-20241113-partinetcomparison"
    )
    by_title = {}
    for jp in proj.glob("J*/job.json"):
        try:
            doc = json.loads(jp.read_text())
        except Exception:
            continue
        title = doc.get("title") or ""
        if title.startswith(("remove duplicates ",)):
            # actual titles are "{picker} {dataset} remove duplicates"
            pass
        if " remove duplicates" in title:
            by_title[title] = doc["uid"]
    return by_title


def enqueue_one(cli, uid: str) -> str:
    status = cli.get_job_status(PROJECT, uid)
    if status in SKIP_ENQUEUE:
        print(f"  skip enqueue {uid} status={status}")
        return status
    cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
    new_status = cli.get_job_status(PROJECT, uid)
    print(f"  enqueue {uid}: {status} -> {new_status}")
    return new_status


def make_remove_dup(cli, dataset: str, picker: str, workspace: str, refine: str, existing: dict) -> dict:
    title = f"{picker} {dataset} remove duplicates"
    if title in existing:
        uid = existing[title]
        status = enqueue_one(cli, uid)
        print(f"  reuse {uid} {title} status={status}")
        return {"dataset": dataset, "picker": picker, "workspace": workspace, "refine": refine, "job": uid, "status": status}

    result = cli.make_job(
        "remove_duplicate_particles",
        PROJECT,
        workspace,
        USER_ID,
        None,
        title,
        "",
        {},
        {"particles": f"{refine}.particles"},
        False,
        None,
        True,
    )
    uid = job_uid(result)
    existing[title] = uid
    status = enqueue_one(cli, uid)
    print(f"  created {uid} {title} status={status}")
    return {"dataset": dataset, "picker": picker, "workspace": workspace, "refine": refine, "job": uid, "status": status}


def phase1(cli) -> None:
    manifest = load_manifest()
    print("=== enqueue extracts ===")
    extract_status = {}
    for uid in EXTRACTS:
        extract_status[uid] = enqueue_one(cli, uid)
    manifest["extracts"] = extract_status

    print("=== queue ready remove-duplicates ===")
    existing = index_titles()
    ready = []
    for row in READY:
        ready.append(make_remove_dup(cli, *row, existing))
    manifest["ready"] = ready
    manifest["skipped"] = [{"refine": "J38", "existing_remove_duplicates": "J467"}]
    save_manifest(manifest)


def status(cli) -> int:
    pending = 0
    for uid in EXTRACTS:
        st = cli.get_job_status(PROJECT, uid)
        print(f"{uid} {st}")
        if st != "completed":
            pending += 1
    print(f"pending={pending}")
    return pending


def phase2(cli) -> None:
    pending = status(cli)
    if pending:
        raise SystemExit(f"{pending} extracts not completed; not queueing deferred remove-duplicates")
    print("=== queue deferred remove-duplicates ===")
    manifest = load_manifest()
    existing = index_titles()
    deferred = []
    for row in DEFERRED:
        deferred.append(make_remove_dup(cli, *row, existing))
    manifest["deferred"] = deferred
    save_manifest(manifest)


def main() -> None:
    phase = sys.argv[1] if len(sys.argv) > 1 else "phase1"
    cli = client.CommandClient(host="localhost", port=39102)
    print("project", cli.get_project(PROJECT)["uid"], "phase", phase, "lane", LANE)
    if phase == "phase1":
        phase1(cli)
    elif phase == "status":
        status(cli)
    elif phase == "phase2":
        phase2(cli)
    else:
        raise SystemExit(f"unknown phase {phase}")


if __name__ == "__main__":
    main()
