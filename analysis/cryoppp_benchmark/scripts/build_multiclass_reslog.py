#!/usr/bin/env python3
"""Multi-class ab-initio route + ResLog on the 2D-route refines, all pickers x datasets (P28).

Template = the hand-built W1 crYOLO chain:
  J470 homo_abinit (abinit_K=2)            particles <- <extract>.particles  (full box)
  J471 hetero_refine                        particles <- J470.particles_unused/class_0/class_1
                                            volume    <- J470.volume_class_0/class_1
  J472/J473 homo_refine_new (one per class) particles/volume <- J471.*_class_k
  J477 reslog                               particles <- <2D-route refine>.particles
10389 (W5): the A and B extracts both feed one abinit (as the 2D route merges them).
10093: chains are labelled by the TRUE picker (J121 crYOLO star -> J122 extract ->
J126 refine; Topaz J127/J128 -> J129 extract -> J133 refine). existing_job_reference.csv
has these two swapped.

Run inside the CryoSPARC master Apptainer (scripts/run_on_master.sh):
  check          live status of every extract and 2D-route refine used here
  build          create missing jobs (by title; never duplicates), leave unqueued
  queue          enqueue cleared extracts, the multi-class chains, and every ResLog
                 whose particle images exist (extract completed) - rerun later for the rest
  status         one line per job: <dataset>_<picker> <role> <uid> <status>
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
MANIFEST = ROOT / "multiclass_reslog_manifest.json"
PROJ_DIR = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing", "completed"}

WS = {"10017": "W1", "10081": "W2", "10093": "W3", "10345": "W4", "10389": "W5", "10532": "W6", "11056": "W7"}
# (dataset, picker) -> (extract job(s), 2D-route refine)
CHAINS = {
    ("10017", "cryolo"): (["J34"], "J38"),
    ("10017", "topaz"): (["J53"], "J66"),
    ("10017", "partinet"): (["J310"], "J345"),
    ("10017", "cryosegnet"): (["J375"], "J379"),
    ("10017", "cryotransformer"): (["J421"], "J425"),
    ("10081", "cryolo"): (["J99"], "J103"),
    ("10081", "topaz"): (["J107"], "J111"),
    ("10081", "partinet"): (["J316"], "J320"),
    ("10081", "cryosegnet"): (["J381"], "J385"),
    ("10081", "cryotransformer"): (["J427"], "J431"),
    ("10093", "cryolo"): (["J122"], "J126"),
    ("10093", "topaz"): (["J129"], "J133"),
    ("10093", "partinet"): (["J322"], "J326"),
    ("10093", "cryosegnet"): (["J387"], "J391"),
    ("10093", "cryotransformer"): (["J433"], "J437"),
    ("10345", "cryolo"): (["J143"], "J147"),
    ("10345", "topaz"): (["J152"], "J156"),
    ("10345", "partinet"): (["J328"], "J332"),
    ("10345", "cryosegnet"): (["J393"], "J397"),
    ("10345", "cryotransformer"): (["J439"], "J443"),
    ("10389", "cryolo"): (["J169", "J175"], "J227"),
    ("10389", "topaz"): (["J196", "J204"], "J230"),
    ("10389", "partinet"): (["J355", "J349"], "J353"),
    ("10389", "cryosegnet"): (["J411", "J415"], "J419"),
    ("10389", "cryotransformer"): (["J457", "J461"], "J465"),
    ("10532", "cryolo"): (["J239"], "J243"),
    ("10532", "topaz"): (["J246"], "J250"),
    ("10532", "partinet"): (["J334"], "J338"),
    ("10532", "cryosegnet"): (["J399"], "J403"),
    ("10532", "cryotransformer"): (["J445"], "J449"),
    ("11056", "cryolo"): (["J262"], "J266"),
    ("11056", "topaz"): (["J269"], "J273"),
    ("11056", "partinet"): (["J340"], "J344"),
    ("11056", "cryosegnet"): (["J405"], "J409"),
    ("11056", "cryotransformer"): (["J451"], "J455"),
}
# Built by hand already (W1 crYOLO): reuse, do not duplicate.
EXISTING = {("10017", "cryolo"): {"abinit": "J470", "hetero": "J471", "refine_class0": "J472",
                                  "refine_class1": "J473", "reslog_2D": "J477"}}


def uid_of(result) -> str:
    return result if isinstance(result, str) else result["uid"]


def index_titles() -> dict:
    by_title = {}
    for jp in PROJ_DIR.glob("J*/job.json"):
        try:
            doc = json.loads(jp.read_text())
        except Exception:
            continue
        t = doc.get("title") or ""
        if t.startswith(("multiclass ", "reslog ")):
            by_title[t] = doc["uid"]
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


def build(cli) -> dict:
    existing = index_titles()
    manifest = {}
    for (ds, picker), (extracts, refine2d) in CHAINS.items():
        key = f"{ds}_{picker}"
        ws = WS[ds]
        print(f"-- {key}")
        if (ds, picker) in EXISTING:
            entry = dict(EXISTING[(ds, picker)])
        else:
            lab = f"multiclass {picker} {ds}"
            abinit = make(cli, existing, "homo_abinit", ws, f"{lab} abinit K2",
                          {"abinit_K": 2, "compute_use_ssd": False},
                          {"particles": f"{extracts[0]}.particles"},
                          extra=[(f"{e}.particles", "particles") for e in extracts[1:]])
            hetero = make(cli, existing, "hetero_refine", ws, f"{lab} hetero K2",
                          {"compute_use_ssd": False},
                          {"particles": f"{abinit}.particles_unused", "volume": f"{abinit}.volume_class_0"},
                          extra=[(f"{abinit}.particles_class_0", "particles"),
                                 (f"{abinit}.particles_class_1", "particles"),
                                 (f"{abinit}.volume_class_1", "volume")])
            r0 = make(cli, existing, "homo_refine_new", ws, f"{lab} refine class 0",
                      {"compute_use_ssd": False},
                      {"particles": f"{hetero}.particles_class_0", "volume": f"{hetero}.volume_class_0"})
            r1 = make(cli, existing, "homo_refine_new", ws, f"{lab} refine class 1",
                      {"compute_use_ssd": False},
                      {"particles": f"{hetero}.particles_class_1", "volume": f"{hetero}.volume_class_1"})
            rl = make(cli, existing, "reslog", ws, f"reslog {picker} {ds} 2D route {refine2d}",
                      {"compute_use_ssd": False}, {"particles": f"{refine2d}.particles"})
            entry = {"abinit": abinit, "hetero": hetero, "refine_class0": r0, "refine_class1": r1,
                     "reslog_2D": rl}
        entry.update({"dataset": ds, "picker": picker, "workspace": ws, "extracts": extracts,
                      "refine_2D": refine2d})
        manifest[key] = entry
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {MANIFEST}")
    return manifest


def enqueue(cli, uid) -> str:
    st = cli.get_job_status(PROJECT, uid)
    if st in ACTIVE:
        return st
    if st in ("failed", "killed"):
        cli.clear_job(PROJECT, uid)
    cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
    new = cli.get_job_status(PROJECT, uid)
    print(f"  enqueue {uid}: {st} -> {new}")
    return new


def queue(cli) -> None:
    manifest = json.loads(MANIFEST.read_text())
    print("=== extracts (cleared ones are re-run with their original params) ===")
    for e in sorted({x for m in manifest.values() for x in m["extracts"]}, key=lambda u: int(u[1:])):
        enqueue(cli, e)
    print("=== multi-class chains ===")
    for key, m in manifest.items():
        for role in ("abinit", "hetero", "refine_class0", "refine_class1"):
            enqueue(cli, m[role])
    print("=== ResLog on 2D-route refines ===")
    # ResLog has no link to the extract, so it only waits for the refine. Queue it only
    # once the particle images exist (all extracts completed); otherwise it would fail.
    held = []
    for key, m in manifest.items():
        ex_ok = all(cli.get_job_status(PROJECT, e) == "completed" for e in m["extracts"])
        if ex_ok:
            enqueue(cli, m["reslog_2D"])
        else:
            held.append(key)
    print(f"ResLog held until extracts complete ({len(held)}): {held}")


def check(cli) -> None:
    for (ds, picker), (extracts, refine2d) in CHAINS.items():
        ex = " ".join(f"{e}={cli.get_job_status(PROJECT, e)}" for e in extracts)
        print(f"{ds} {picker:15} extract {ex} | 2D refine {refine2d}={cli.get_job_status(PROJECT, refine2d)}")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    cli = client.CommandClient(host="localhost", port=39102)
    print("project", cli.get_project(PROJECT)["uid"], "mode", mode)
    if mode == "check":
        check(cli)
    elif mode == "status":
        # one line per job: <dataset>_<picker> <role> <uid> <status>
        for key, m in json.loads(MANIFEST.read_text()).items():
            for role in ("abinit", "hetero", "refine_class0", "refine_class1", "reslog_2D"):
                print(f"{key} {role} {m[role]} {cli.get_job_status(PROJECT, m[role])}")
    elif mode == "build":
        build(cli)
    elif mode == "queue":
        queue(cli)
    else:
        raise SystemExit(f"unknown mode {mode}")


if __name__ == "__main__":
    main()
