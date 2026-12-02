"""P28 workspace inventory: uid, title, job count, jobs exclusive to it, size on disk. Read-only."""
import sys, os
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
ws = cli.list_workspaces("P28")
jobs = cli.get_jobs_by_status("P28", None) if False else None
allj = cli.list_jobs("P28")
print("n_jobs_total", len(allj))
from collections import defaultdict
byws = defaultdict(list)
for j in allj:
    for w in j.get("workspace_uids", []):
        byws[w].append(j)
for w in sorted(ws, key=lambda w: int(w["uid"][1:])):
    js = byws[w["uid"]]
    excl = [j for j in js if len(j.get("workspace_uids", [])) == 1]
    nums = sorted(int(j["uid"][1:]) for j in js)
    print(f'{w["uid"]}\t{w.get("title")!r}\tdeleted={w.get("deleted")}\tjobs={len(js)}\texclusive={len(excl)}\t'
          f'range=J{nums[0] if nums else "-"}-J{nums[-1] if nums else "-"}\tsize_GB={sum((j.get("job_dir_size") or 0) for j in excl)/1e9:.1f}')
multi = [j for j in allj if len(j.get("workspace_uids", [])) > 1]
print("jobs in >1 workspace:", len(multi), sorted({tuple(j["workspace_uids"]) for j in multi}))
