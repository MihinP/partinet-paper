"""Test: is the 10389 CryoTransformer 3.9 A GS-FSC a mask artefact?

Re-runs the three best-class CryoTransformer refines (J1185 r1, J1188 r2, J1193 r3) with the SAME inputs
(hetero class particles + volume) and SAME random seed, but refine_mask=static with a fixed soft mask
instead of the dynamic (auto-tightened) mask. Masks come from each replicate's own final map:
lowpass 15 A, threshold 0.15 x max (encloses ~156-162 A, urease size), dilate 8 px (5 A), soft pad 31 px (20 A).
Volume Tools (J1608/J1609/J1612) OOMs: the slurm_4.7.0 lane ignores mem_gb_override for CPU jobs (fixed 8 GB),
so masks are built by scripts/make_softmask.sbatch and imported (J1614-J1616). First refines J1610/J1611/J1613
were wired to the failed Volume Tools jobs and are left cleared (building). Workspace W10; refines 64 GB.
Usage: scripts/run_on_master.sh scripts/softmask_10389_ct.py build|queue|status
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

P, WS, USER = "P28", "W10", "681c3d9de49e4ae943ecef50"
LANE = "slurm_4.7.0"
OUT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/10389_softmask_manifest.json")
# replicate: (original refine, hetero job, class, threshold = 0.15 x max of 15 A-lowpassed map)
REPS = {"r1": ("J1185", "J1183", 1, 0.0110), "r2": ("J1188", "J1187", 0, 0.0108), "r3": ("J1193", "J1191", 1, 0.0110)}
IMPORT = {"r1": "J1614", "r2": "J1615", "r3": "J1616"}   # import_volumes, output imported_mask_1

cli = client.CommandClient(host="localhost", port=39102)
uid_of = lambda r: r if isinstance(r, str) else r["uid"]
man = json.loads(OUT.read_text()) if OUT.is_file() else {}


def build():
    for r, (orig, het, k, thr) in REPS.items():
        if r in man and man[r].get("mask_import"):
            print(r, "exists", man[r]); continue
        vt = IMPORT[r]
        seed = cli.get_job(P, orig, "params_base")["params_base"]["random_seed"]["value"]
        rf = uid_of(cli.make_job("homo_refine_new", P, WS, USER, None,
                                 f"10389_v2 cryotransformer refine class {k} {r} SOFTMASK", "",
                                 {"refine_mask": "static", "random_seed": seed},
                                 {"particles": f"{het}.particles_class_{k}", "volume": f"{het}.volume_class_{k}",
                                  "mask": f"{vt}.imported_mask_1"}, False, None, False))
        cli.set_cluster_job_custom_vars(P, rf, {"mem_gb_override": "64"})
        man[r] = {"orig": orig, "mask_import": vt, "refine": rf, "seed": seed, "threshold": thr}
        print(r, man[r])
    OUT.write_text(json.dumps(man, indent=1))


def queue():
    for r, d in man.items():
        for u in (d["mask_import"], d["refine"]):
            if cli.get_job_status(P, u) in ("building", "failed", "killed"):
                cli.enqueue_job(P, u, LANE, USER)
            print(r, u, cli.get_job_status(P, u))


def status():
    for r, d in man.items():
        print(r, {u: cli.get_job_status(P, u) for u in (d["mask_import"], d["refine"])})


{"build": build, "queue": queue, "status": status}[sys.argv[1] if len(sys.argv) > 1 else "status"]()
