import pathlib
p=pathlib.Path("/opt/cryosparc_master/cryosparc_command/command_core/__init__.py")
lines=p.read_text().splitlines()
for name in ("def job_connect_result(", "def job_connect_group("):
    for i,l in enumerate(lines):
        if l.startswith(name):
            print("\n".join(lines[i:i+25]))
            print('---')
            break
