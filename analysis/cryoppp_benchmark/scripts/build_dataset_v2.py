#!/usr/bin/env python3
"""Same uniform re-process as 10017_v2 (scripts/build_10017_v2.py) for the other six CryoPPP
datasets, each in its own P28 workspace "<ds>_v2".

Per picker (micrographs <- the dataset's CTF exposures; Import Micrographs + CTF linked in):
    import_particles | topaz_extract (raw CTF exposures, original Topaz settings)
    -> remove_duplicate_particles  min_dist_A = half the smallest principal extent of the model
    -> extract_micrographs_cpu_parallel  box = smallest FFT-friendly size >= 1.9x the longest
       principal extent, no binning; flip_y False for CryoSegNet / CryoTransformer, else True
    -> x3 (r1..r3): homo_abinit K=2 -> hetero_refine K=2 -> homo_refine_new per class
10389 is two micrograph sets (A: J192, B: J166): one import / topaz_extract per set, both
feed one Remove Duplicates and one extract (two extracts if extract refuses a 2nd mic input).

Run inside the CryoSPARC master (scripts/run_on_master.sh):
  build_dataset_v2.py <ds|all|ds,ds> build|queue|status [picker,picker]
  e.g. build_dataset_v2.py all build partinet_v2   (10017 included; existing manifests are merged)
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
PROJ_DIR = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
LAB = "/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m"
N_REP = 3
ACTIVE = {"queued", "launched", "started", "running", "waiting", "processing", "finalizing"}
IMPORT_BASE = {"ignore_blob": True, "query_cut_suff": 4, "source_cut_suff": 4, "remove_leading_uid": True,
               "enable_validation": True, "location_exists": True}
TOPAZ = {"exec_path": "/stornext/System/data/software/rhel/9/base/structbio/topaz/0.2.5/bin/topaz",
         "pretrained": "ResNet16 (64 units)", "par_diam": 15, "num_distribute": 1,
         "scale_mode": "manual", "scale": 8}

# sets: (pick-file name, import-micrographs job, CTF job)
DATASETS = {
    "10017": {"sets": [("10017", "J3", "J4")], "min_dist_A": 45, "box": 192, "topaz_radius": 15},  # W8, built by
    # build_10017_v2.py (same titles); only partinet_v2 is built here for 10017
    "10081": {"sets": [("10081", "J96", "J97")], "min_dist_A": 50, "box": 160, "topaz_radius": 12},
    "10093": {"sets": [("10093", "J119", "J120")], "min_dist_A": 90, "box": 400, "topaz_radius": 15},
    "10345": {"sets": [("10345", "J140", "J141")], "min_dist_A": 30, "box": 224, "topaz_radius": 15},
    "10389": {"sets": [("10389A", "J191", "J192"), ("10389B", "J165", "J166")], "min_dist_A": 80, "box": 512,
              "topaz_radius": 15},
    "10532": {"sets": [("10532", "J235", "J236")], "min_dist_A": 35, "box": 256, "topaz_radius": 15},
    "11056": {"sets": [("11056", "J257", "J258")], "min_dist_A": 30, "box": 300, "topaz_radius": 15},
}
PICKERS = {
    "partinet": {"star": LAB + "/partinet_star_files/conf_0.1/{n}.star", "pick_stats": False, "flip_y": True},
    "cryolo": {"star": LAB + "/crYOLO_pretrained/{n}/boxfiles/CRYOSPARC/cryosparc.star", "pick_stats": True,
               "flip_y": True},
    "topaz": {"topaz": True, "flip_y": True},
    "cryosegnet": {"star": str(ROOT) + "/picks/cryosegnet/{n}/star_files/{n}.star", "pick_stats": False,
                   "flip_y": False},
    "cryotransformer": {"star": str(ROOT) + "/picks/cryotransformer/{n}/{n}.star", "pick_stats": True,
                        "flip_y": False},
    # PartiNet re-picked 2026-11-19 with current PartiNet (y-flip fixed, commit 8ab9ecf):
    # scripts/partinet_v2_pick.sbatch, conf 0.1 -> extract flip_y False
    "partinet_v2": {"star": LAB + "/partinet_star_files_v2/conf_0.1/{n}.star", "pick_stats": False,
                    "flip_y": False},
}
MEM_GB = {"10389": "64"}   # 512 px box: 24 GB default OOMs in refine (J1120 etc.)
GPU_TYPES = {"homo_abinit", "hetero_refine", "homo_refine_new"}


def manifest_path(ds: str) -> Path:
    return ROOT / f"{ds}_v2_manifest.json"


def uid_of(result) -> str:
    return result if isinstance(result, str) else result["uid"]


def find_workspace(cli, title):
    for w in cli.list_workspaces(PROJECT):
        if w.get("title") == title and not w.get("deleted"):
            return w["uid"]
    return None


def index_titles(prefix: str) -> dict:
    by_title = {}
    for jp in PROJ_DIR.glob("J*/job.json"):
        try:
            doc = json.loads(jp.read_text())
        except Exception:  # noqa: BLE001
            continue
        if (doc.get("title") or "").startswith(prefix) and not doc.get("deleted"):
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
    mem = MEM_GB.get(title.split("_v2 ")[0])
    if mem and jtype in GPU_TYPES:
        cli.set_cluster_job_custom_vars(PROJECT, uid, {"mem_gb_override": mem})
    print(f"  created {uid} {jtype} {title!r}" + (f" mem {mem} GB" if mem and jtype in GPU_TYPES else ""))
    return uid


def build(cli, ds: str, pickers) -> None:
    cfg = DATASETS[ds]
    wst = f"{ds}_v2"
    ws = find_workspace(cli, wst)
    if ws is None:
        ws = uid_of(cli.create_empty_workspace(
            PROJECT, USER_ID, None, wst,
            f"EMPIAR-{ds} re-process: 5 pickers, rmdup {cfg['min_dist_A']} A, box {cfg['box']}, "
            "3x (abinit K2 -> hetero K2 -> refine per class)"))
        print(f"created workspace {ws} {wst!r}")
    else:
        print(f"reuse workspace {ws} {wst!r}")
    for _, imp, ctf in cfg["sets"]:
        for j in (imp, ctf):
            cli.job_add_to_workspace(PROJECT, j, ws)
            print(f"  linked {j} -> {ws}")
    exposures = [f"{ctf}.exposures" for _, _, ctf in cfg["sets"]]
    existing = index_titles(f"{wst} ")
    d, box = cfg["min_dist_A"], cfg["box"]
    mp = manifest_path(ds)
    manifest = json.loads(mp.read_text()) if mp.exists() else \
        {"dataset": ds, "workspace": ws, "min_dist_A": d, "box_px": box, "pickers": {}}
    for picker, pc in PICKERS.items():
        if picker not in pickers:
            continue
        lab = f"{wst} {picker}"
        print(f"-- {ds} {picker}")
        srcs, src_particles, stars = [], [], []
        for (name, _, ctf), exp in zip(cfg["sets"], exposures):
            suff = f" {name}" if len(cfg["sets"]) > 1 else ""
            if pc.get("topaz"):
                s = make(cli, existing, "topaz_extract", ws, f"{lab} topaz extract{suff}",
                         {**TOPAZ, "radius": cfg["topaz_radius"]}, {"micrographs": exp})
                src_particles.append(f"{s}.particles")
            else:
                star = pc["star"].format(n=name)
                params = {**IMPORT_BASE, "particle_meta_path": star}
                if pc["pick_stats"]:
                    params["pick_stats_exists"] = True
                s = make(cli, existing, "import_particles", ws, f"{lab} import{suff}", params, {"micrographs": exp})
                src_particles.append(f"{s}.imported_particles")
                stars.append(star)
            srcs.append(s)
        rd = make(cli, existing, "remove_duplicate_particles", ws, f"{lab} rmdup {d}A", {"min_dist_A": d},
                  {"particles": src_particles[0], "micrographs": exposures[0]},
                  extra=[(p, "particles") for p in src_particles[1:]] + [(e, "micrographs") for e in exposures[1:]])
        ex_params = {"box_size_pix": box, "flip_y": pc["flip_y"], "compute_num_cores": 8}
        ex_title = f"{lab} extract {box}px"
        try:
            exs = [make(cli, existing, "extract_micrographs_cpu_parallel", ws, ex_title, ex_params,
                        {"micrographs": exposures[0], "particles": f"{rd}.particles_kept"},
                        extra=[(e, "micrographs") for e in exposures[1:]])]
        except Exception as e:  # noqa: BLE001  (2nd micrograph input refused -> one extract per set)
            print(f"  single extract failed ({e}); one extract per micrograph set")
            exs = [make(cli, existing, "extract_micrographs_cpu_parallel", ws, f"{ex_title} {name}", ex_params,
                        {"micrographs": exp, "particles": f"{rd}.particles_kept"})
                   for (name, _, _), exp in zip(cfg["sets"], exposures)]
        reps = {}
        for r in range(1, N_REP + 1):
            ab = make(cli, existing, "homo_abinit", ws, f"{lab} abinit K2 r{r}",
                      {"abinit_K": 2, "compute_use_ssd": False}, {"particles": f"{exs[0]}.particles"},
                      extra=[(f"{x}.particles", "particles") for x in exs[1:]])
            het = make(cli, existing, "hetero_refine", ws, f"{lab} hetero K2 r{r}", {"compute_use_ssd": False},
                       {"particles": f"{ab}.particles_unused", "volume": f"{ab}.volume_class_0"},
                       extra=[(f"{ab}.particles_class_0", "particles"), (f"{ab}.particles_class_1", "particles"),
                              (f"{ab}.volume_class_1", "volume")])
            rf = [make(cli, existing, "homo_refine_new", ws, f"{lab} refine class {k} r{r}",
                       {"compute_use_ssd": False},
                       {"particles": f"{het}.particles_class_{k}", "volume": f"{het}.volume_class_{k}"})
                  for k in (0, 1)]
            reps[f"r{r}"] = {"abinit": ab, "hetero": het, "refine_class0": rf[0], "refine_class1": rf[1]}
        manifest["pickers"][picker] = {"source": srcs, "source_type": "topaz_extract" if pc.get("topaz")
                                       else "import_particles", "star": stars, "flip_y": pc["flip_y"],
                                       "rmdup": rd, "extract": exs, "replicates": reps}
    manifest_path(ds).write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {manifest_path(ds)}")


def all_jobs(m: dict, pickers=None):
    for picker, p in m["pickers"].items():
        if pickers and picker not in pickers:
            continue
        for i, s in enumerate(p["source"] if isinstance(p["source"], list) else [p["source"]]):
            yield picker, f"source{i}", s
        yield picker, "rmdup", p["rmdup"]
        for i, x in enumerate(p["extract"] if isinstance(p["extract"], list) else [p["extract"]]):
            yield picker, f"extract{i}", x
        for r, rep in p["replicates"].items():
            for role in ("abinit", "hetero", "refine_class0", "refine_class1"):
                yield picker, f"{role}_{r}", rep[role]


def queue(cli, ds: str, pickers) -> None:
    m = json.loads(manifest_path(ds).read_text())
    for picker, role, uid in all_jobs(m, pickers):
        st = cli.get_job_status(PROJECT, uid)
        if st not in ACTIVE and st != "completed":
            if st in ("failed", "killed"):
                cli.clear_job(PROJECT, uid)
            cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
            st = cli.get_job_status(PROJECT, uid)
        print(f"{ds} {picker:16} {role:20} {uid:6} {st}")


def status(cli, ds: str, pickers) -> None:
    m = json.loads(manifest_path(ds).read_text())
    counts: dict = {}
    for picker, role, uid in all_jobs(m, pickers):
        st = cli.get_job_status(PROJECT, uid)
        counts[st] = counts.get(st, 0) + 1
        print(f"{ds} {picker:16} {role:20} {uid:6} {st}")
    print(ds, "totals", counts, "| workspace", m["workspace"])


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    mode = sys.argv[2] if len(sys.argv) > 2 else "status"
    pickers = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    if mode == "build" and not pickers:
        pickers = [p for p in PICKERS if p != "partinet_v2"]
    if mode == "build" and which in ("all", "10017") and pickers != ["partinet_v2"]:
        sys.exit("10017's original pickers belong to build_10017_v2.py; build 10017 with partinet_v2 only")
    cli = client.CommandClient(host="localhost", port=39102)
    for ds in (DATASETS if which == "all" else which.split(",")):
        {"build": build, "queue": queue, "status": status}[mode](cli, ds, pickers)


if __name__ == "__main__":
    main()
