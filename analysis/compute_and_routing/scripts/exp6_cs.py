#!/usr/bin/env python3
"""exp6 CryoSPARC driver for P23 (EMPIAR-10676). Runs inside the live master container:

    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/exp6_cs.py upstream   # W3 import movies -> motion -> CTF
    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/exp6_cs.py chains     # per-threshold import -> extract -> 2D
    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/exp6_cs.py status     # read-only summary
    bash ../cryoppp_ablation/scripts/run_on_master.sh scripts/exp6_cs.py jobstatus motion ctf   # "STATUS <key> <uid> <status>"

Job parameters mirror the original P23 jobs: J1/J2/J4 for upstream and J15 -> J14 -> J17 for the exp2 chain.
CommandClient drops keyword arguments, so every call is positional (see CRYOSPARC_API_HANDOVER.md).
UIDs are kept in exp6_conf_sweep/cs_manifest.json; a rerun reuses them instead of creating duplicates.
Add --no-enqueue to create jobs without queueing them.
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
# Per-job cluster template vars. A30, not the lane default P100: P100 kills multi-GPU patch motion.
CLUSTER_VARS = {"gpu_type": os.environ.get("CRYOSPARC_GPU_TYPE", "A30"), "mem_gb_override": "100"}
WS_TITLE = "exp6 PartiNet conf sweep"
DATA = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/EMPIAR_10676/data")
EXP6 = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation/exp6_conf_sweep")
MANIFEST = EXP6 / "cs_manifest.json"
N_MOVIES = 2484
CHAIN_THRESHOLDS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]


def tag(t: float) -> str:
    return f"{t:.2f}"


def star_for(t: float) -> Path:
    return EXP6 / "stars" / f"partinet_conf_{tag(t)}.star"


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"project": PROJECT, "jobs": {}}


def save_manifest(m: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=2) + "\n")


def as_uid(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        return result["uid"]
    raise TypeError(f"unexpected return {result!r}")


def workspace(cli, m: dict) -> str:
    if m.get("workspace"):
        return m["workspace"]
    for w in cli.list_workspaces(PROJECT) or []:
        if w.get("title") == WS_TITLE and not w.get("deleted"):
            m["workspace"] = w["uid"]
            break
    else:
        # project_uid, user_id, created_by_job_uid, title, desc
        m["workspace"] = as_uid(cli.create_empty_workspace(
            PROJECT, USER_ID, None, WS_TITLE,
            "PartiNet conf-0 pick on PartiNet-denoised micrographs, thresholded per chain",
        ))
        print(f"created workspace {m['workspace']}")
    save_manifest(m)
    return m["workspace"]


def make_job(cli, m, key, job_type, title, params, connects, do_layout=False) -> str:
    if key in m["jobs"]:
        uid = m["jobs"][key]
        print(f"  reuse {uid} {key} status={cli.get_job_status(PROJECT, uid)}")
        return uid
    uid = as_uid(cli.make_job(
        job_type, PROJECT, workspace(cli, m), USER_ID, None, title, "",
        params, connects, False, None, do_layout,
    ))
    m["jobs"][key] = uid
    save_manifest(m)
    print(f"  created {uid} {key} ({job_type}) status={cli.get_job_status(PROJECT, uid)}")
    return uid


def enqueue(cli, uids: list[str]) -> None:
    for uid in uids:
        status = cli.get_job_status(PROJECT, uid)
        if status != "building":
            print(f"  skip enqueue {uid}: status={status}")
            continue
        cli.set_cluster_job_custom_vars(PROJECT, uid, CLUSTER_VARS)
        cli.enqueue_job(PROJECT, uid, LANE, USER_ID)
        print(f"  enqueued {uid} -> {cli.get_job_status(PROJECT, uid)}")


def upstream(cli, m: dict, do_enqueue: bool) -> None:
    movies = [p for p in (DATA / "0706.apoF.1_set2").glob("*.tif") if p.stat().st_size > 1_000_000]
    if len(movies) != N_MOVIES:
        raise SystemExit(f"expected {N_MOVIES} non-empty movies, found {len(movies)}; is the download finished?")
    imp = make_job(cli, m, "import_movies", "import_movies", "exp6 import movies", {
        "blob_paths": str(DATA / "0706.apoF.1_set2" / "*.tif"),
        "gainref_path": str(DATA / "apoF_set2_gain.mrc"),
        "psize_A": 0.4,
        "accel_kv": 300,
        "cs_mm": 2.7,
        "total_dose_e_per_A2": 67,
    }, {})
    mot = make_job(cli, m, "motion", "patch_motion_correction_multi", "exp6 patch motion", {
        "compute_num_gpus": 4,
        "memoryfix2": True,
        "output_f16": True,
        "output_fcrop_factor": "1/2",
    }, {"movies": f"{imp}.imported_movies"})
    # 16-bit output, as in J2 (the source of EMPIAR_10676/16bit_motioncorrect); J3 is the float32 run.
    f16 = (cli.get_job(PROJECT, mot).get("params_spec") or {}).get("output_f16", {}).get("value")
    if f16 is not True:
        raise SystemExit(f"{mot} output_f16={f16!r}; expected True (16-bit motion correction)")
    print(f"  {mot} output_f16=True (16-bit micrographs)")
    ctf = make_job(cli, m, "ctf", "patch_ctf_estimation_multi", "exp6 patch CTF", {
        "compute_num_gpus": 4,
    }, {"exposures": f"{mot}.micrographs"}, do_layout=True)
    proj_dir = cli.get_project(PROJECT)["project_dir"]
    m["motioncorrected_dir"] = f"{proj_dir}/{mot}/motioncorrected"
    save_manifest(m)
    print(f"motioncorrected dir: {m['motioncorrected_dir']}")
    if do_enqueue:
        enqueue(cli, [imp, mot, ctf])


def chains(cli, m: dict, do_enqueue: bool) -> None:
    mot, ctf = m["jobs"].get("motion"), m["jobs"].get("ctf")
    if not (mot and ctf):
        raise SystemExit("run `upstream` first")
    for uid in (mot, ctf):
        status = cli.get_job_status(PROJECT, uid)
        if status != "completed":
            raise SystemExit(f"{uid} is {status}; wait for upstream to complete")
    missing = [str(star_for(t)) for t in CHAIN_THRESHOLDS if not star_for(t).is_file()]
    if missing:
        raise SystemExit(f"missing STAR files (run submit_exp6.sh first): {missing}")
    for t in CHAIN_THRESHOLDS:
        k = tag(t)
        print(f"conf {k}")
        imp = make_job(cli, m, f"import_{k}", "import_particles", f"exp6 conf{k} import", {
            "particle_meta_path": str(star_for(t)),
            "query_cut_suff": 4,
            "source_cut_suff": 4,
            "enable_validation": True,
            "location_exists": True,
        }, {"micrographs": f"{mot}.micrographs"})
        ext = make_job(cli, m, f"extract_{k}", "extract_micrographs_multi", f"exp6 conf{k} extract", {
            "box_size_pix": 640,
            "bin_size_pix": 80,
            "compute_num_gpus": 4,
            "output_f16": True,
        }, {"micrographs": f"{ctf}.exposures", "particles": f"{imp}.imported_particles"})
        c2d = make_job(cli, m, f"class2d_{k}", "class_2D_new", f"exp6 conf{k} 2D", {
            "compute_num_gpus": 4,
            "compute_use_ssd": False,
        }, {"particles": f"{ext}.particles"}, do_layout=(t == CHAIN_THRESHOLDS[-1]))
        if do_enqueue:
            enqueue(cli, [imp, ext, c2d])


def n_items(job: dict, group: str):
    for g in job.get("output_result_groups") or []:
        if g.get("name") == group:
            return g.get("num_items")
    return None


def status(cli, m: dict) -> None:
    print(json.dumps({"workspace": m.get("workspace"), "motioncorrected_dir": m.get("motioncorrected_dir")}))
    rows = []
    for key, uid in m["jobs"].items():
        job = cli.get_job(PROJECT, uid)
        group = {"import": "imported_particles", "extract": "particles", "class2d": "particles"}.get(
            key.split("_")[0])
        rows.append({"key": key, "uid": uid, "type": job.get("job_type"), "status": job.get("status"),
                     "n_particles": n_items(job, group) if group else None})
        print(json.dumps(rows[-1]))
    m["status"] = rows
    save_manifest(m)


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] not in {"upstream", "chains", "status", "jobstatus", "setvars"}:
        raise SystemExit(__doc__)
    do_enqueue = "--no-enqueue" not in args
    cli = client.CommandClient(host="localhost", port=39102)
    print(f"project {cli.get_project(PROJECT)['title']} lane {LANE}")
    m = load_manifest()
    if args[0] == "setvars":  # apply CLUSTER_VARS to already-queued jobs by manifest key
        for key in args[1:]:
            uid = m["jobs"][key]
            cli.set_cluster_job_custom_vars(PROJECT, uid, CLUSTER_VARS)
            print(f"{key} {uid} vars={cli.get_job(PROJECT, uid).get('cluster_job_custom_vars')} status={cli.get_job_status(PROJECT, uid)}")
        return
    if args[0] == "jobstatus":  # read-only; never writes the manifest
        for key in args[1:]:
            uid = m["jobs"].get(key)
            print(f"STATUS {key} {uid} {cli.get_job_status(PROJECT, uid) if uid else 'missing'}")
        return
    {"upstream": upstream, "chains": chains}.get(args[0], lambda c, mm, _e: status(c, mm))(cli, m, do_enqueue)


if __name__ == "__main__":
    main()
