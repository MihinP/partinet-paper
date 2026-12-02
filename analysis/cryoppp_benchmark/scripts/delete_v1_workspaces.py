"""Delete P28 v1 (W1-W7): the jobs in v2_scoring/v1_deletion_plan.csv (v1-exclusive, not ancestors of any v2 job;
user-approved 2026-11-25), then the workspaces (shared jobs only lose the W1-W7 tag). Logs every job."""
import sys, csv, time
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102, timeout=3600)
plan = [r["job"] for r in csv.DictReader(open(sys.argv[1]))]
V2 = {f"W{i}" for i in range(8, 15)}
ok, bad = 0, []
for u in sorted(plan, key=lambda u: -int(u[1:])):           # children before parents
    j = cli.get_job("P28", u)
    assert not set(j.get("workspace_uids", [])) & V2, u      # safety: never touch a v2 job
    if j.get("deleted"):
        continue
    try:
        cli.delete_job("P28", u, False, False, False)          # relayout=False, nofail=False, force=False
        ok += 1
        print(f"{time.strftime('%H:%M:%S')} deleted {u} {j['job_type']}", flush=True)
    except Exception as e:
        bad.append((u, str(e)[:200])); print(f"FAILED {u}: {e}", flush=True)
print("jobs deleted", ok, "failed", bad, flush=True)
if not bad:
    owner = cli.get_project("P28")["owner_user_id"]
    for w in [f"W{i}" for i in range(1, 8)]:
        print(w, cli.delete_workspace("P28", w, owner), flush=True)
    cli.layout_tree("P28")
print("done", flush=True)
