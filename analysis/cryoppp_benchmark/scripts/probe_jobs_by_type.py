import pathlib, os, sys
sys.path.insert(0, "/opt/cryosparc_master")
p = pathlib.Path("/opt/cryosparc_master/cryosparc_command/command_core/__init__.py")
lines = p.read_text().splitlines()
for name in ("def get_jobs_by_type", "def get_job("):
    for i,l in enumerate(lines):
        if l.startswith(name):
            print("\n".join(lines[i:i+25]))
            print("---")
            break
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
# try variants
for args in [
    ("P25", "homo_refine_new"),
]:
    try:
        r = cli.get_jobs_by_type(*args)
        print("args", args, "->", type(r), (r[:2] if isinstance(r,list) else r))
    except Exception as e:
        print("args", args, "ERR", e)
# get_job for known J379
doc = cli.get_job("P25", "J379")
print("J379 type", type(doc), "title", doc.get("title") if isinstance(doc,dict) else doc)
# list from project dir as fallback for index
