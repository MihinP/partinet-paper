import pathlib
p = pathlib.Path("/opt/cryosparc_master/cryosparc_command/command_core/__init__.py")
lines = p.read_text().splitlines()
for i,l in enumerate(lines):
    if l.startswith("def make_job("):
        print("\n".join(lines[i:i+50]))
        break
