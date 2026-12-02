"""ResLog on every user-marked good-class homo refine of the CryoPPP v2 replicates (105, v2_scoring/v2_job_reference.csv).
One reslog per refine, in the refine's workspace, particles <- J<refine>.particles. Reuses jobs by title (never duplicates).
Usage (in master container): queue_v2_reslog.py build|queue|status   Writes v2_scoring/v2_reslog_manifest.csv on build."""
import csv, json, os, sys
from pathlib import Path
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
P, USER_ID, LANE = "P28", "681c3d9de49e4ae943ecef50", os.environ.get("CRYOSPARC_LANE", "slurm_4.7.0")
ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
REF, MAN = ROOT / "v2_scoring/v2_job_reference.csv", ROOT / "v2_scoring/v2_reslog_manifest.csv"
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
ACTIVE = {"queued", "launched", "started", "running", "waiting", "completed"}
cli = client.CommandClient(host="localhost", port=39102)
mode = sys.argv[1] if len(sys.argv) > 1 else "status"
if mode == "build":
    titles = {}
    for jp in PROJ.glob("J*/job.json"):
        try:
            d = json.loads(jp.read_text())
        except Exception:
            continue
        if d.get("job_type") == "reslog" and not d.get("deleted"):
            titles[d.get("title", "")] = d["uid"]
    rows = []
    for r in csv.DictReader(REF.open()):
        title = f"reslog v2 {r['dataset']} {r['picker_name']} {r['replicate']} J{r['job']}"
        uid = titles.get(title)
        if uid is None:
            res = cli.make_job("reslog", P, r["workspace"], USER_ID, None, title, "", {"compute_use_ssd": False},
                               {"particles": f"J{r['job']}.particles"}, False, None, False)
            uid = res if isinstance(res, str) else res["uid"]
            print("created", uid, title, flush=True)
        rows.append({"dataset": r["dataset"], "picker": r["picker_name"], "replicate": r["replicate"],
                     "refine_job": f"J{r['job']}", "workspace": r["workspace"], "reslog_job": uid})
    with MAN.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("manifest", len(rows))
elif mode == "queue":
    for r in csv.DictReader(MAN.open()):
        st = cli.get_job_status(P, r["reslog_job"])
        if st in ACTIVE:
            continue
        if st in ("failed", "killed"):
            cli.clear_job(P, r["reslog_job"])
        cli.enqueue_job(P, r["reslog_job"], LANE, USER_ID)
        print("enqueued", r["reslog_job"], st, "->", cli.get_job_status(P, r["reslog_job"]), flush=True)
else:
    from collections import Counter
    sts = [(r, cli.get_job_status(P, r["reslog_job"])) for r in csv.DictReader(MAN.open())]
    print(Counter(s for _, s in sts))
    for r, s in sts:
        if s not in ("completed", "queued", "running", "launched", "started"):
            print(r["reslog_job"], r["dataset"], r["picker"], r["replicate"], s)
