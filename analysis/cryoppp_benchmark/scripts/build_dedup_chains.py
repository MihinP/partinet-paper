#!/usr/bin/env python3
"""Re-run both routes for all 35 dataset x picker with per-dataset Remove Duplicates.

Minimum separation = half the smallest principal extent of the deposited model, rounded
(10017 45, 10081 50, 10093 90, 10345 30, 10389 80, 10532 35, 11056 30 A). CryoSPARC's 2D
classification default (20 A) is too small for these particles; on 10389 PartiNet,
CryoSegNet and CryoTransformer put several picks on one particle, and copies landing in
opposite half-sets inflate GS-FSC / ResLog.

2D route (keeps the user's existing Select 2D choices):
    Select 2D -> Remove Duplicates -> ab initio -> refine (blob <- full-size extract, as in
    the original refine) -> ResLog
Multi-class route:
    extract -> Remove Duplicates -> ab initio K=2 -> hetero refine K=2 -> refine class 0 / 1
Everything else uses CryoSPARC defaults, same as the original chains.

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh):
  build    create jobs (idempotent: reuses jobs by title), write dedup_manifest.json
  queue    enqueue every job; ResLog only once its extracts are completed
  status   live status per chain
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
PROJ_DIR = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
MC_MANIFEST = ROOT / "multiclass_reslog_manifest.json"
MANIFEST = ROOT / "dedup_manifest.json"
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}
MIN_DIST_A = {"10017": 45, "10081": 50, "10093": 90, "10345": 30, "10389": 80, "10532": 35, "11056": 30}


def disk_job(uid: str) -> dict:
    return json.loads((PROJ_DIR / uid / "job.json").read_text())


def conns(doc: dict, slot: str) -> list[dict]:
    return [c for g in doc.get("input_slot_groups") or [] if g["name"] == slot for c in g.get("connections") or []]


def plan() -> dict:
    """Upstream wiring for each chain, read from the original 2D-route refine."""
    out = {}
    for key, m in json.loads(MC_MANIFEST.read_text()).items():
        refine = disk_job(m["refine_2D"])
        abinit_uid = conns(refine, "particles")[0]["job_uid"]
        selects = [f"{c['job_uid']}.{c['group_name']}" for c in conns(disk_job(abinit_uid), "particles")]
        override = [f"{s['job_uid']}.{s['group_name']}.{s['result_name']}"
                    for c in conns(refine, "particles") for s in c.get("slots") or []
                    if s.get("slot_name") == "blob" and s["job_uid"] != c["job_uid"]]
        mics = []
        for e in m["extracts"]:
            for c in conns(disk_job(e), "micrographs"):
                src = f"{c['job_uid']}.{c['group_name']}"
                if src not in mics:
                    mics.append(src)
        out[key] = {**m, "selects": selects, "blob_override": override[0] if override else None,
                    "micrographs": mics, "min_dist_A": MIN_DIST_A[m["dataset"]]}
    return out


def uid_of(result) -> str:
    return result if isinstance(result, str) else result["uid"]


def index_titles() -> dict:
    by_title = {}
    for jp in PROJ_DIR.glob("J*/job.json"):
        try:
            doc = json.loads(jp.read_text())
        except Exception:
            continue
        if (doc.get("title") or "").startswith("dedup ") and not doc.get("deleted"):
            by_title[doc["title"]] = doc["uid"]
    return by_title


def make(cli, existing, jtype, ws, title, params, connects, extra=()):
    if title in existing:
        print(f"  reuse {existing[title]} {title!r}")
        return existing[title]
    uid = uid_of(cli.make_job(jtype, PROJECT, ws, USER_ID, None, title, "", params, connects,
                              False, None, False))
    for src, dest_slot in extra:
        cli.job_connect_group(PROJECT, src, f"{uid}.{dest_slot}")
    existing[title] = uid
    print(f"  created {uid} {jtype} {title!r}")
    return uid


def rmdup(cli, existing, ws, title, particles, mics, dist):
    return make(cli, existing, "remove_duplicate_particles", ws, title, {"min_dist_A": dist},
                {"particles": particles[0], "micrographs": mics[0]},
                extra=[(p, "particles") for p in particles[1:]] + [(m, "micrographs") for m in mics[1:]])


def build(cli) -> None:
    existing = index_titles()
    manifest = {}
    for key, p in plan().items():
        ds, picker, ws, d = p["dataset"], p["picker"], p["workspace"], p["min_dist_A"]
        lab = f"dedup {d}A {picker} {ds}"
        print(f"-- {key} ({d} A)")
        # 2D route
        rd2 = rmdup(cli, existing, ws, f"{lab} 2D rmdup", p["selects"], p["micrographs"], d)
        ab2 = make(cli, existing, "homo_abinit", ws, f"{lab} 2D abinit", {"compute_use_ssd": False},
                   {"particles": f"{rd2}.particles_kept"})
        rf2 = make(cli, existing, "homo_refine_new", ws, f"{lab} 2D refine", {"compute_use_ssd": False},
                   {"particles": f"{ab2}.particles_class_0", "volume": f"{ab2}.volume_class_0"})
        if p["blob_override"]:
            ok = cli.job_connect_result(PROJECT, p["blob_override"], f"{rf2}.particles.0.blob")
            print(f"  blob {p['blob_override']} -> {rf2}.particles.0.blob ok={ok}")
        rl2 = make(cli, existing, "reslog", ws, f"{lab} 2D reslog", {"compute_use_ssd": False},
                   {"particles": f"{rf2}.particles"})
        # multi-class route
        rdm = rmdup(cli, existing, ws, f"{lab} MC rmdup", [f"{e}.particles" for e in p["extracts"]],
                    p["micrographs"], d)
        abm = make(cli, existing, "homo_abinit", ws, f"{lab} MC abinit K2",
                   {"abinit_K": 2, "compute_use_ssd": False}, {"particles": f"{rdm}.particles_kept"})
        het = make(cli, existing, "hetero_refine", ws, f"{lab} MC hetero K2", {"compute_use_ssd": False},
                   {"particles": f"{abm}.particles_unused", "volume": f"{abm}.volume_class_0"},
                   extra=[(f"{abm}.particles_class_0", "particles"), (f"{abm}.particles_class_1", "particles"),
                          (f"{abm}.volume_class_1", "volume")])
        r0 = make(cli, existing, "homo_refine_new", ws, f"{lab} MC refine class 0", {"compute_use_ssd": False},
                  {"particles": f"{het}.particles_class_0", "volume": f"{het}.volume_class_0"})
        r1 = make(cli, existing, "homo_refine_new", ws, f"{lab} MC refine class 1", {"compute_use_ssd": False},
                  {"particles": f"{het}.particles_class_1", "volume": f"{het}.volume_class_1"})
        manifest[key] = {**p, "rmdup_2D": rd2, "abinit_2D": ab2, "refine_2D_dedup": rf2, "reslog_2D_dedup": rl2,
                         "rmdup_MC": rdm, "abinit_MC": abm, "hetero_MC": het,
                         "refine_MC_class0": r0, "refine_MC_class1": r1}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {MANIFEST} ({len(manifest)} chains)")


ROLES = ["rmdup_2D", "abinit_2D", "refine_2D_dedup", "rmdup_MC", "abinit_MC", "hetero_MC",
         "refine_MC_class0", "refine_MC_class1"]


def enqueue(cli, uid) -> str:
    st = cli.get_job_status(PROJECT, uid)
    if st in ACTIVE or st == "completed":
        return st
    if st in ("failed", "killed"):
        cli.clear_job(PROJECT, uid)
    cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
    return cli.get_job_status(PROJECT, uid)


def queue(cli) -> None:
    manifest = json.loads(MANIFEST.read_text())
    held = []
    for key, m in manifest.items():
        ex = {e: cli.get_job_status(PROJECT, e) for e in m["extracts"]}
        sts = [f"{m[r]}:{enqueue(cli, m[r])}" for r in ROLES]
        if all(s == "completed" for s in ex.values()):
            sts.append(f"{m['reslog_2D_dedup']}:{enqueue(cli, m['reslog_2D_dedup'])}")
        else:
            held.append(key)
        print(f"{key:26} extracts {ex} | {' '.join(sts)}")
    print(f"ResLog held until extracts complete ({len(held)}): {held}")


def status(cli) -> None:
    manifest = json.loads(MANIFEST.read_text())
    counts: dict = {}
    for key, m in manifest.items():
        row = []
        for r in ROLES + ["reslog_2D_dedup"]:
            st = cli.get_job_status(PROJECT, m[r])
            counts[st] = counts.get(st, 0) + 1
            row.append(f"{m[r]}:{st[:4]}")
        print(f"{key:26} {' '.join(row)}")
    print("totals", counts)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    cli = client.CommandClient(host="localhost", port=39102)
    if mode == "plan":
        for k, p in plan().items():
            print(k, p["min_dist_A"], p["selects"], p["extracts"], p["micrographs"], p["blob_override"])
        return
    {"build": build, "queue": queue, "status": status}[mode](cli)


if __name__ == "__main__":
    main()
