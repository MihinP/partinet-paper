import sys
sys.path.insert(0, "/opt/cryosparc_master")

# Find mongo handle
import cryosparc_command.command_core as core
mongo = core.mongo
db = mongo.db
job = db["jobs"].find_one({"project_uid": "P25", "uid": "J419"}, {"output_result_groups": 1, "uid": 1})
groups = job["output_result_groups"]
updated = False
for g in groups:
    if g.get("name") != "particles":
        continue
    names = [c.get("name") for c in g.get("contains") or []]
    print("contains before", names)
    if "location" not in names:
        g["contains"].append({
            "uid": "J419-R4",
            "type": "particle.location",
            "group_name": "particles",
            "name": "location",
            "passthrough": True,
        })
        updated = True
    print("contains after", [c.get("name") for c in g["contains"]])

if updated:
    db["jobs"].update_one(
        {"project_uid": "P25", "uid": "J419"},
        {"$set": {"output_result_groups": groups}},
    )
    print("mongo updated")
else:
    print("location already present")

from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
print("clear", cli.clear_job("P25", "J477"))
print("status", cli.get_job_status("P25", "J477"))
# drop existing particles connection and reconnect so location is included
try:
    cli.job_connected_group_clear("P25", "J477.particles", 0)
    print("cleared existing particles connection")
except Exception as e:
    print("clear connection", type(e).__name__, e)
ok = cli.job_connect_group("P25", "J419.particles", "J477.particles")
print("reconnect group ok", ok)
job = cli.get_job("P25", "J477")
for g in job.get("input_slot_groups") or []:
    if g.get("name") != "particles":
        continue
    for c in g.get("connections") or []:
        mapped = ["%s<-%s" % (sl.get("slot_name"), sl.get("result_name")) for sl in (c.get("slots") or [])]
        print(" connection", mapped)
errs = job.get("errors_build_inputs") or job.get("errors_build_params")
print("build errs", job.get("errors_build_inputs"), job.get("errors_build_params"))
st = cli.enqueue_job("P25", "J477", "slurm_4.7.0", "681c3d9de49e4ae943ecef50")
print("enqueue", st, cli.get_job_status("P25", "J477"))
