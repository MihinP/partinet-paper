import os, sys
assert os.environ.get("CRYOSPARC_LICENSE_ID")
sys.path.insert(0, "/opt/cryosparc_master")
# Find server-side definition
import subprocess, pathlib
roots = [
    pathlib.Path("/opt/cryosparc_master/cryosparc_command"),
]
for root in roots:
    for p in root.rglob("*.py"):
        try:
            txt = p.read_text(errors="ignore")
        except Exception:
            continue
        if "def job_connect_group" in txt:
            print("FILE", p)
            # print function and a bit after
            lines = txt.splitlines()
            for i,l in enumerate(lines):
                if "def job_connect_group" in l:
                    print("\n".join(lines[i:i+40]))
                    print("---")
