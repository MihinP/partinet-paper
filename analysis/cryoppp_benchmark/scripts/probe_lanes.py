import os, sys
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
for m in sorted(dir(cli)):
    if "lane" in m.lower() or "cluster" in m.lower() or "schedul" in m.lower():
        print(m)
# try common getters
for name in ("get_scheduler_targets", "get_lanes", "get_cluster_info", "get_resources"):
    fn=getattr(cli, name, None)
    if fn:
        try:
            print(name, fn())
        except Exception as e:
            try:
                print(name, fn("P25"))
            except Exception as e2:
                print(name, "err", e, e2)
# inspect enqueue_job signature
import pathlib
lines=pathlib.Path("/opt/cryosparc_master/cryosparc_command/command_core/__init__.py").read_text().splitlines()
for i,l in enumerate(lines):
    if l.startswith("def enqueue_job("):
        print("\n".join(lines[i:i+35])); break
