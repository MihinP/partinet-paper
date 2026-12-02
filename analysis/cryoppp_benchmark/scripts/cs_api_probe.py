lines = open("/opt/cryosparc_master/cryosparc_command/command_core/__init__.py").read().splitlines()
for a, b in ((3030, 3078), (5129, 5200)):
    print("\n".join(lines[a-1:b]))
