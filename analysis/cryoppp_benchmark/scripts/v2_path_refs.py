"""Do any kept (v2) jobs reference files inside to-be-deleted job dirs via params (paths)? Read-only."""
import sys, csv, re, json
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
dele = {r["job"] for r in csv.DictReader(open(sys.argv[1]))}
allj = cli.list_jobs("P28")
hits = []
for j in allj:
    if j["uid"] in dele: continue
    s = json.dumps(j.get("params_spec", {}))
    for m in set(re.findall(r"CS-20241113-partinetcomparison/(J\d+)/", s)):
        if m in dele: hits.append((j["uid"], j["job_type"], m))
print("kept jobs with param paths into deleted dirs:", hits)
