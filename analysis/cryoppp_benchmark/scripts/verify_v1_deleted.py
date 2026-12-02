import sys
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
for j in (1507, 1552, 1622, 1308, 286, 289):
    d = cli.get_job("P28", f"J{j}"); print(j, d.get("deleted"), d.get("deleted_at"), d["status"], d.get("workspace_uids"), d["job_type"])
