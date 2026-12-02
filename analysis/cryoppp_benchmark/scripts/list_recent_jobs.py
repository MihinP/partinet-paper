"""List P28 jobs in a range: uid, workspace, type, status, parents, particles, GS-FSC. Usage: list_recent_jobs.py START END"""
import sys
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
a, b = int(sys.argv[1]), int(sys.argv[2])
for n in range(a, b + 1):
    try:
        d = cli.get_job("P28", f"J{n}")
    except Exception:
        continue
    if not isinstance(d, dict):
        continue
    parents = sorted({c["job_uid"] for g in d.get("input_slot_groups", []) for c in g.get("connections", [])})
    ptcl = [f'{o["name"]}:{o.get("num_items")}' for o in d.get("output_result_groups", []) if o.get("type") == "particle"]
    fsc = None
    for k in ("output_group_images",):
        pass
    for r in (d.get("output_results") or []):
        pass
    gs = d.get("output_result_groups")
    ev = None
    try:
        for o in d.get("output_result_groups", []):
            if o.get("type") == "volume":
                ev = o.get("summary", {})
    except Exception:
        pass
    print(f'J{n} {",".join(d.get("workspace_uids", []))} {d["job_type"]} {d["status"]} parents={parents} '
          f'title="{d.get("title","")}" ptcl={ptcl} created={str(d.get("created_at"))[:16]}')
