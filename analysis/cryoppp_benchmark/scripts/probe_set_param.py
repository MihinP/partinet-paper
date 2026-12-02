import pathlib, sys
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
for m in sorted(dir(cli)):
    if any(k in m.lower() for k in ("param", "set_", "build", "valid")):
        print(m)
lines=pathlib.Path("/opt/cryosparc_master/cryosparc_command/command_core/__init__.py").read_text().splitlines()
for name in ("def job_set_param", "def set_job_param", "def job_set_params"):
    for i,l in enumerate(lines):
        if l.startswith(name):
            print("\n".join(lines[i:i+45]))
            print("---")
            break
# live status J374 J420
for j in ("J374","J420","J426"):
    try:
        print(j, cli.get_job_status("P25", j), cli.get_job("P25", j, "title", "params_spec", "errors_build_params", "status"))
    except Exception as e:
        print(j, e)
