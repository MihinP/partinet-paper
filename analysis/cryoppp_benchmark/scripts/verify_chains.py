import json, os, sys
from pathlib import Path
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
manifest = json.loads(Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/new_job_manifest.json").read_text())
bad=[]
for entry in manifest:
    refine = entry["refine"]
    st = cli.get_job_status("P28", refine)
    picker=entry["picker"]; ds=entry["dataset"]
    print(f"{picker} {ds} refine={refine} status={st}")
    if st != "building":
        bad.append((refine, st))
    # check abinit has 2 particle parents for W5
    if ds == "10389":
        job = cli.get_job("P28", entry["abinit"])
        parents = job.get("parents") or []
        print(f"  abinit {entry['abinit']} parents={parents}")
        # also check input connections count
        for g in job.get("input_slot_groups") or []:
            if g.get("name")=="particles":
                cons=g.get("connections") or []
                print(f"  particles connections={[c.get('job_uid') for c in cons]}")
                if len(cons) < 2:
                    bad.append((entry["abinit"], f"only {len(cons)} particle inputs"))
print("BAD", bad)
