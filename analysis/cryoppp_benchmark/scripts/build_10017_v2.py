#!/usr/bin/env python3
"""EMPIAR-10017 re-process in a new P28 workspace "10017_v2": all 5 pickers, one uniform tree,
3 replicate refinement trees per picker (for per-picker statistics).

Per picker (micrographs always <- J4.exposures; J3/J4 are linked into the workspace):
    import_particles | topaz_extract (raw J4 exposures, J48 settings)
    -> remove_duplicate_particles  min_dist_A = 45 (half the smallest 6CVM dimension, 88.7 A)
    -> extract_micrographs_cpu_parallel  box 192 px (340 A, ~1.9x the 181 A particle), no binning,
       flip_y as in each picker's original chain (False for CryoSegNet / CryoTransformer)
    -> x3 (r1..r3): homo_abinit K=2 -> hetero_refine K=2 -> homo_refine_new per class
Every job gets CryoSPARC's own random seed, so replicates differ.

Run inside the CryoSPARC master (scripts/run_on_master.sh):
  build   create workspace + jobs (idempotent: reuses jobs by title), write 10017_v2_manifest.json
  queue   enqueue every job (CryoSPARC waits for inputs)
  status  live status per job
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
WS_TITLE = "10017_v2"
ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
PROJ_DIR = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
MANIFEST = ROOT / "10017_v2_manifest.json"
MICS = ("J3", "J4")
EXPOSURES = "J4.exposures"
MIN_DIST_A = 45
BOX = 192
N_REP = 3
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}
IMPORT_BASE = {"ignore_blob": True, "query_cut_suff": 4, "source_cut_suff": 4, "remove_leading_uid": True,
               "enable_validation": True, "location_exists": True}
LAB = "/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m"
PICKERS = {
    "partinet": {"star": f"{LAB}/partinet_star_files/conf_0.1/10017.star", "pick_stats": False, "flip_y": True},
    "cryolo": {"star": f"{LAB}/crYOLO_pretrained/10017/boxfiles/CRYOSPARC/cryosparc.star", "pick_stats": True,
               "flip_y": True},
    "topaz": {"topaz": {"exec_path": "/stornext/System/data/software/rhel/9/base/structbio/topaz/0.2.5/bin/topaz",
                        "pretrained": "ResNet16 (64 units)", "par_diam": 15, "num_distribute": 1,
                        "scale_mode": "manual", "scale": 8, "radius": 15}, "flip_y": True},
    "cryosegnet": {"star": str(ROOT / "picks/cryosegnet/10017/star_files/10017.star"), "pick_stats": False,
                   "flip_y": False},
    "cryotransformer": {"star": str(ROOT / "picks/cryotransformer/10017/10017.star"), "pick_stats": True,
                        "flip_y": False},
}


def uid_of(result) -> str:
    return result if isinstance(result, str) else result["uid"]


def find_workspace(cli):
    for w in cli.list_workspaces(PROJECT):
        if w.get("title") == WS_TITLE and not w.get("deleted"):
            return w["uid"]
    return None


def index_titles() -> dict:
    by_title = {}
    for jp in PROJ_DIR.glob("J*/job.json"):
        try:
            doc = json.loads(jp.read_text())
        except Exception:  # noqa: BLE001
            continue
        if (doc.get("title") or "").startswith(f"{WS_TITLE} ") and not doc.get("deleted"):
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


def build(cli) -> None:
    ws = find_workspace(cli)
    if ws is None:
        ws = uid_of(cli.create_empty_workspace(PROJECT, USER_ID, None, WS_TITLE,
                                               "EMPIAR-10017 re-process: 5 pickers, rmdup 45 A, box 192, "
                                               "3x (abinit K2 -> hetero K2 -> refine per class)"))
        print(f"created workspace {ws} {WS_TITLE!r}")
    else:
        print(f"reuse workspace {ws}")
    for j in MICS:
        cli.job_add_to_workspace(PROJECT, j, ws)
        print(f"  linked {j} -> {ws}")
    existing = index_titles()
    manifest = {"workspace": ws, "min_dist_A": MIN_DIST_A, "box_px": BOX, "pickers": {}}
    for picker, cfg in PICKERS.items():
        lab = f"{WS_TITLE} {picker}"
        print(f"-- {picker}")
        if "topaz" in cfg:
            src = make(cli, existing, "topaz_extract", ws, f"{lab} topaz extract", cfg["topaz"],
                       {"micrographs": EXPOSURES})
            src_particles = f"{src}.particles"
        else:
            params = {**IMPORT_BASE, "particle_meta_path": cfg["star"]}
            if cfg["pick_stats"]:
                params["pick_stats_exists"] = True
            src = make(cli, existing, "import_particles", ws, f"{lab} import", params, {"micrographs": EXPOSURES})
            src_particles = f"{src}.imported_particles"
        rd = make(cli, existing, "remove_duplicate_particles", ws, f"{lab} rmdup {MIN_DIST_A}A",
                  {"min_dist_A": MIN_DIST_A}, {"particles": src_particles, "micrographs": EXPOSURES})
        ex = make(cli, existing, "extract_micrographs_cpu_parallel", ws, f"{lab} extract {BOX}px",
                  {"box_size_pix": BOX, "flip_y": cfg["flip_y"], "compute_num_cores": 8},
                  {"micrographs": EXPOSURES, "particles": f"{rd}.particles_kept"})
        reps = {}
        for r in range(1, N_REP + 1):
            ab = make(cli, existing, "homo_abinit", ws, f"{lab} abinit K2 r{r}",
                      {"abinit_K": 2, "compute_use_ssd": False}, {"particles": f"{ex}.particles"})
            het = make(cli, existing, "hetero_refine", ws, f"{lab} hetero K2 r{r}", {"compute_use_ssd": False},
                       {"particles": f"{ab}.particles_unused", "volume": f"{ab}.volume_class_0"},
                       extra=[(f"{ab}.particles_class_0", "particles"), (f"{ab}.particles_class_1", "particles"),
                              (f"{ab}.volume_class_1", "volume")])
            rf = [make(cli, existing, "homo_refine_new", ws, f"{lab} refine class {k} r{r}",
                       {"compute_use_ssd": False},
                       {"particles": f"{het}.particles_class_{k}", "volume": f"{het}.volume_class_{k}"})
                  for k in (0, 1)]
            reps[f"r{r}"] = {"abinit": ab, "hetero": het, "refine_class0": rf[0], "refine_class1": rf[1]}
        manifest["pickers"][picker] = {"source": src, "source_type": "topaz_extract" if "topaz" in cfg
                                       else "import_particles", "star": cfg.get("star"), "flip_y": cfg["flip_y"],
                                       "rmdup": rd, "extract": ex, "replicates": reps}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {MANIFEST}")


def all_jobs(m: dict):
    for picker, p in m["pickers"].items():
        for role in ("source", "rmdup", "extract"):
            yield picker, role, p[role]
        for r, rep in p["replicates"].items():
            for role in ("abinit", "hetero", "refine_class0", "refine_class1"):
                yield picker, f"{role}_{r}", rep[role]


def queue(cli) -> None:
    m = json.loads(MANIFEST.read_text())
    for picker, role, uid in all_jobs(m):
        st = cli.get_job_status(PROJECT, uid)
        if st not in ACTIVE and st != "completed":
            if st in ("failed", "killed"):
                cli.clear_job(PROJECT, uid)
            cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
            st = cli.get_job_status(PROJECT, uid)
        print(f"{picker:16} {role:20} {uid:6} {st}")


def status(cli) -> None:
    m = json.loads(MANIFEST.read_text())
    counts: dict = {}
    for picker, role, uid in all_jobs(m):
        st = cli.get_job_status(PROJECT, uid)
        counts[st] = counts.get(st, 0) + 1
        print(f"{picker:16} {role:20} {uid:6} {st}")
    print("totals", counts, "| workspace", m["workspace"])


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    cli = client.CommandClient(host="localhost", port=39102)
    {"build": build, "queue": queue, "status": status}[mode](cli)


if __name__ == "__main__":
    main()
