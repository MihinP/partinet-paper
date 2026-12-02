import os, sys
assert os.environ.get("CRYOSPARC_LICENSE_ID"), "license missing"
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
proj = cli.get_project("P25")
print("project", proj["uid"], proj.get("title"))
ws = cli.list_workspaces("P25")
print("workspaces", [w.get("uid") for w in (ws or [])])
for m in sorted(dir(cli)):
    if any(k in m.lower() for k in ("connect", "make_job", "get_job", "enqueue", "clear")):
        print("method", m)
