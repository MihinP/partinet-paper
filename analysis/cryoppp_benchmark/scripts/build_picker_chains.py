#!/usr/bin/env python3
"""Build unqueued CryoSegNet / CryoTransformer job chains in CryoSPARC P28.

Must run inside the CryoSPARC master Apptainer (see CRYOSPARC_API_HANDOVER.md).
Creates import → extract → 2D → select → abinit → refine chains matching
existing PartiNet/crYOLO templates. Does NOT enqueue jobs.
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
ABLATION_ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
MANIFEST_PATH = ABLATION_ROOT / "new_job_manifest.json"
CSV_PATH = ABLATION_ROOT / "existing_job_reference.csv"

# dataset -> workspace, CTF job, box size, optional bin_small
DATASETS = {
    "10017": {"ws": "W1", "ctf": "J4", "box": 128, "bin_small": 64},
    "10081": {"ws": "W2", "ctf": "J97", "box": 144, "bin_small": 64},
    "10093": {"ws": "W3", "ctf": "J120", "box": 320, "bin_small": 64},
    "10345": {"ws": "W4", "ctf": "J141", "box": 180, "bin_small": 64},
    "10389A": {"ws": "W5", "ctf": "J192", "box": 324, "bin_small": None},
    "10389B": {"ws": "W5", "ctf": "J166", "box": 324, "bin_small": None},
    "10532": {"ws": "W6", "ctf": "J236", "box": 180, "bin_small": 64},
    "11056": {"ws": "W7", "ctf": "J258", "box": 400, "bin_small": 64},
}

PICKERS = ("cryosegnet", "cryotransformer")


def star_path(picker: str, dataset: str) -> str:
    if picker == "cryosegnet":
        return str(ABLATION_ROOT / "picks" / "cryosegnet" / dataset / "star_files" / f"{dataset}.star")
    return str(ABLATION_ROOT / "picks" / "cryotransformer" / dataset / f"{dataset}.star")


def job_uid(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        return result["uid"]
    raise TypeError(f"Unexpected make_job return: {type(result)} {result!r}")


def extract_particles_group(meta: dict) -> str:
    """With bin_size_pix_small, extract emits particles_small; otherwise particles."""
    return "particles_small" if meta.get("bin_small") is not None else "particles"


def import_params(picker: str, star: str) -> dict:
    params = {
        "ignore_blob": True,
        "particle_meta_path": star,
        "query_cut_suff": 4,
        "remove_leading_uid": True,
        "source_cut_suff": 4,
        "enable_validation": True,
        "location_exists": True,
    }
    # CryoTransformer stars emit pick_stats; strict checking requires this.
    if picker == "cryotransformer":
        params["pick_stats_exists"] = True
    return params


def index_jobs_by_title(cli) -> dict:
    """Map exact job title -> uid for resume (positional-safe API + disk fallback)."""
    by_title = {}
    types = [
        "import_particles",
        "extract_micrographs_cpu_parallel",
        "class_2D_new",
        "select_2D",
        "homo_abinit",
        "homo_refine_new",
    ]
    # Signature: project_uid, workspace_uid=None, types=[], fields=[]
    try:
        jobs = cli.get_jobs_by_type(PROJECT, None, types, ["title", "uid", "type"]) or []
        for doc in jobs:
            title = doc.get("title") or ""
            if title:
                by_title[title] = doc["uid"]
    except Exception as e:
        print(f"  get_jobs_by_type failed: {e!r}; falling back to disk")

    # Disk fallback / merge (covers titles if API fields incomplete)
    proj_dir = Path(
        "/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/"
        "CS-20241113-partinetcomparison"
    )
    for jdir in proj_dir.glob("J*"):
        jp = jdir / "job.json"
        if not jp.exists():
            continue
        try:
            doc = json.loads(jp.read_text())
        except Exception:
            continue
        title = doc.get("title") or ""
        if title and title not in by_title:
            by_title[title] = doc["uid"]
        elif title and title in by_title:
            pass
        # Prefer live disk for our new titled jobs
        if title and title.startswith(("cryosegnet ", "cryotransformer ")):
            by_title[title] = doc["uid"]
    return by_title


def make_job(cli, job_type, workspace_uid, title, desc, params, connects, do_layout=False, existing=None):
    """Positional-only make_job (keywords are dropped by CommandClient). Reuse by title if present."""
    if existing and title in existing:
        uid = existing[title]
        status = cli.get_job_status(PROJECT, uid)
        print(f"  reuse {uid} ({job_type}) status={status} title={title!r}")
        return uid
    result = cli.make_job(
        job_type,
        PROJECT,
        workspace_uid,
        USER_ID,
        None,
        title,
        desc,
        params,
        connects,
        False,
        None,
        do_layout,
    )
    uid = job_uid(result)
    status = cli.get_job_status(PROJECT, uid)
    print(f"  created {uid} ({job_type}) status={status} title={title!r}")
    if status != "building":
        print(f"  WARNING: expected building, got {status}")
    if existing is not None:
        existing[title] = uid
    return uid


def build_linear_chain(cli, picker: str, dataset: str, meta: dict, do_layout_last: bool = True, existing=None) -> dict:
    ws = meta["ws"]
    ctf = meta["ctf"]
    box = meta["box"]
    star = star_path(picker, dataset)
    label = f"{picker} {dataset}"
    part_grp = extract_particles_group(meta)

    extract_params = {
        "compute_num_cores": 8,
        "box_size_pix": box,
        "flip_y": False,  # CryoSegNet/CryoTransformer coords need no y-flip (2026-11-11)
    }
    if meta.get("bin_small") is not None:
        extract_params["bin_size_pix_small"] = meta["bin_small"]

    import_uid = make_job(
        cli,
        "import_particles",
        ws,
        f"{label} import",
        f"Import {picker} picks for {dataset}",
        import_params(picker, star),
        {"micrographs": f"{ctf}.exposures"},
        existing=existing,
    )
    extract_uid = make_job(
        cli,
        "extract_micrographs_cpu_parallel",
        ws,
        f"{label} extract",
        "",
        extract_params,
        {
            "micrographs": f"{ctf}.exposures",
            "particles": f"{import_uid}.imported_particles",
        },
        existing=existing,
    )
    class2d_uid = make_job(
        cli,
        "class_2D_new",
        ws,
        f"{label} 2D",
        "",
        {"compute_use_ssd": False, "compute_num_gpus": 4},
        {"particles": f"{extract_uid}.{part_grp}"},
        existing=existing,
    )
    select_uid = make_job(
        cli,
        "select_2D",
        ws,
        f"{label} select 2D",
        "",
        {},
        {
            "particles": f"{class2d_uid}.particles",
            "templates": f"{class2d_uid}.class_averages",
        },
        existing=existing,
    )
    abinit_uid = make_job(
        cli,
        "homo_abinit",
        ws,
        f"{label} abinit",
        "",
        {"compute_use_ssd": False},
        {"particles": f"{select_uid}.particles_selected"},
        existing=existing,
    )
    refine_uid = make_job(
        cli,
        "homo_refine_new",
        ws,
        f"{label} refine",
        "",
        {"compute_use_ssd": False},
        {
            "particles": f"{abinit_uid}.particles_class_0",
            "volume": f"{abinit_uid}.volume_class_0",
        },
        do_layout=do_layout_last,
        existing=existing,
    )
    if meta.get("bin_small") is not None:
        # Like the crYOLO/Topaz/PartiNet refines: 2D + abinit run on the binned particles,
        # but the refine reconstructs the FULL-size extract (blob slot override).
        ok = cli.job_connect_result(PROJECT, f"{extract_uid}.particles.blob", f"{refine_uid}.particles.0.blob")
        print(f"  refine {refine_uid} blob <- {extract_uid}.particles.blob (ok={ok})")
    return {
        "dataset": dataset,
        "picker": picker,
        "workspace": ws,
        "import": import_uid,
        "extract": extract_uid,
        "class_2D": class2d_uid,
        "select_2D": select_uid,
        "abinit": abinit_uid,
        "refine": refine_uid,
        "star": star,
    }


def build_partial_to_select(cli, picker: str, dataset: str, meta: dict, existing=None) -> dict:
    """W5 half-chain through select_2D only."""
    ws = meta["ws"]
    ctf = meta["ctf"]
    box = meta["box"]
    star = star_path(picker, dataset)
    label = f"{picker} {dataset}"
    part_grp = extract_particles_group(meta)

    extract_params = {
        "compute_num_cores": 8,
        "box_size_pix": box,
        "flip_y": False,  # CryoSegNet/CryoTransformer coords need no y-flip (2026-11-11)
    }

    import_uid = make_job(
        cli,
        "import_particles",
        ws,
        f"{label} import",
        f"Import {picker} picks for {dataset}",
        import_params(picker, star),
        {"micrographs": f"{ctf}.exposures"},
        existing=existing,
    )
    extract_uid = make_job(
        cli,
        "extract_micrographs_cpu_parallel",
        ws,
        f"{label} extract",
        "",
        extract_params,
        {
            "micrographs": f"{ctf}.exposures",
            "particles": f"{import_uid}.imported_particles",
        },
        existing=existing,
    )
    class2d_uid = make_job(
        cli,
        "class_2D_new",
        ws,
        f"{label} 2D",
        "",
        {"compute_use_ssd": False, "compute_num_gpus": 4},
        {"particles": f"{extract_uid}.{part_grp}"},
        existing=existing,
    )
    select_uid = make_job(
        cli,
        "select_2D",
        ws,
        f"{label} select 2D",
        "",
        {},
        {
            "particles": f"{class2d_uid}.particles",
            "templates": f"{class2d_uid}.class_averages",
        },
        existing=existing,
    )
    return {
        "dataset": dataset,
        "picker": picker,
        "workspace": ws,
        "import": import_uid,
        "extract": extract_uid,
        "class_2D": class2d_uid,
        "select_2D": select_uid,
        "star": star,
    }


def connect_extra_particles(cli, dest_job_uid: str, source: str) -> None:
    """Attach an additional particles input (for W5 merged abinit).

    job_connect_group(project_uid, source_group, dest_group) with groups like
    'J12.particles_selected' -> 'J99.particles'.
    """
    dest = f"{dest_job_uid}.particles"
    ok = cli.job_connect_group(PROJECT, source, dest)
    print(f"  connected {source} -> {dest} (ok={ok})")


def build_w5_merged(cli, picker: str, existing=None) -> dict:
    a = build_partial_to_select(cli, picker, "10389A", DATASETS["10389A"], existing=existing)
    b = build_partial_to_select(cli, picker, "10389B", DATASETS["10389B"], existing=existing)
    label = f"{picker} 10389"
    # Create abinit with A selected particles, then attach B.
    abinit_uid = make_job(
        cli,
        "homo_abinit",
        "W5",
        f"{label} abinit",
        "Merged 10389A+B selected particles",
        {"compute_use_ssd": False},
        {"particles": f"{a['select_2D']}.particles_selected"},
        existing=existing,
    )
    # Ensure B is connected (idempotent-ish: clear+reconnect is risky; try connect and ignore if already)
    try:
        connect_extra_particles(cli, abinit_uid, f"{b['select_2D']}.particles_selected")
    except Exception as e:
        print(f"  note connecting B particles: {e!r}")
    refine_uid = make_job(
        cli,
        "homo_refine_new",
        "W5",
        f"{label} refine",
        "",
        {"compute_use_ssd": False},
        {
            "particles": f"{abinit_uid}.particles_class_0",
            "volume": f"{abinit_uid}.volume_class_0",
        },
        do_layout=True,
        existing=existing,
    )
    return {
        "dataset": "10389",
        "picker": picker,
        "workspace": "W5",
        "A": a,
        "B": b,
        "abinit": abinit_uid,
        "refine": refine_uid,
    }


def update_csv(manifest: list) -> None:
    # Append refine end jobs for cryosegnet / cryotransformer
    existing = CSV_PATH.read_text() if CSV_PATH.exists() else "dataset,picker,workspace,job\n"
    lines = [ln for ln in existing.strip().splitlines() if ln.strip()]
    header = lines[0] if lines else "dataset,picker,workspace,job"
    rows = lines[1:] if len(lines) > 1 else []
    # Drop prior cryosegnet/cryotransformer rows if re-run
    rows = [r for r in rows if ",cryosegnet," not in r and ",cryotransformer," not in r]
    for entry in manifest:
        picker = entry["picker"]
        if "refine" in entry and entry.get("dataset") == "10389":
            rows.append(f"10389,{picker},w5,{entry['refine'].lstrip('J')}")
        elif "refine" in entry:
            ds = entry["dataset"]
            ws = entry["workspace"].lower()
            rows.append(f"{ds},{picker},{ws},{entry['refine'].lstrip('J')}")
    CSV_PATH.write_text(header + "\n" + "\n".join(rows) + "\n")
    print(f"Updated {CSV_PATH}")


def main() -> None:
    cli = client.CommandClient(host="localhost", port=39102)
    proj = cli.get_project(PROJECT)
    print("project", proj["uid"], proj.get("title"))
    workspaces = [w.get("uid") for w in (cli.list_workspaces(PROJECT) or [])]
    print("workspaces", workspaces)

    print("Indexing existing jobs by title for resume...")
    existing = index_jobs_by_title(cli)
    print(f"  indexed {len(existing)} titled jobs")

    manifest: list = []
    linear = ["10017", "10081", "10093", "10345", "10532", "11056"]
    for picker in PICKERS:
        print(f"\n=== {picker} linear datasets ===")
        for ds in linear:
            print(f"-- {picker} {ds}")
            manifest.append(
                build_linear_chain(cli, picker, ds, DATASETS[ds], existing=existing)
            )
        print(f"\n=== {picker} W5 10389 A+B merge ===")
        manifest.append(build_w5_merged(cli, picker, existing=existing))

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {MANIFEST_PATH}")
    update_csv(manifest)
    print("Done. Jobs left in building (not queued).")


if __name__ == "__main__":
    main()
