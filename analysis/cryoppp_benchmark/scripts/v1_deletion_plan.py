"""Which P28 jobs can go if only the v2 workspaces (W8-W14) are kept? Read-only.
Keep = every job in W8-W14 plus all of their ancestors (input connections, recursively). Delete = the rest of W1-W7."""
import sys, json, csv
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
V1 = {f"W{i}" for i in range(1, 8)}; V2 = {f"W{i}" for i in range(8, 15)}
allj = {j["uid"]: j for j in cli.list_jobs("P28")}
parents = {u: {c["job_uid"] for g in j.get("input_slot_groups", []) for c in g.get("connections", [])} for u, j in allj.items()}
keep = {u for u, j in allj.items() if set(j.get("workspace_uids", [])) & V2}
stack = list(keep)
while stack:
    u = stack.pop()
    for p in parents.get(u, ()):
        if p in allj and p not in keep:
            keep.add(p); stack.append(p)
orphans = [u for u, j in allj.items() if not set(j.get("workspace_uids", [])) & (V1 | V2)]
delete = sorted((u for u, j in allj.items() if u not in keep and set(j.get("workspace_uids", [])) & V1), key=lambda u: int(u[1:]))
ancestors_v1_only = sorted((u for u in keep if not set(allj[u].get("workspace_uids", [])) & V2), key=lambda u: int(u[1:]))
print("total", len(allj), "keep", len(keep), "delete", len(delete), "orphans(no ws)", len(orphans))
print("v1-only jobs kept because v2 depends on them:", len(ancestors_v1_only))
for u in ancestors_v1_only:
    j = allj[u]; print("  keep", u, j["workspace_uids"], j["job_type"], j["status"], repr(j.get("title", "")))
sz = sum(allj[u].get("job_dir_size") or 0 for u in delete)
print(f"delete size {sz/1e9:.1f} GB")
from collections import Counter
print(Counter(allj[u]["status"] for u in delete), Counter(allj[u]["job_type"] for u in delete).most_common(12))
running = [u for u in delete if allj[u]["status"] in ("running", "queued", "launched", "started", "waiting")]
print("active among delete:", running)
with open(sys.argv[1], "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["job", "workspaces", "type", "status", "title", "size_GB"])
    for u in delete:
        j = allj[u]; w.writerow([u, ";".join(j["workspace_uids"]), j["job_type"], j["status"], j.get("title", ""), round((j.get("job_dir_size") or 0)/1e9, 2)])
