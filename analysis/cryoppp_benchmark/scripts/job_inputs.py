"""Print input connections (job, output group) for P28 jobs. Usage: job_inputs.py J1 J2 ..."""
import sys
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
for j in sys.argv[1:]:
    d = cli.get_job("P28", j)
    conns = [f'{g["name"]}<-{c["job_uid"]}.{c["group_name"]}' for g in d.get("input_slot_groups", []) for c in g.get("connections", [])]
    p = d.get("params_spec", {})
    print(j, d["job_type"], conns, {k: v.get("value") for k, v in p.items()})
