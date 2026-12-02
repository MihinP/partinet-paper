import sys
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
for n in range(468, 502):
    uid = "J%d" % n
    st = cli.get_job_status("P28", uid)
    job = cli.get_job("P28", uid, "title", "errors_run")
    errs = job.get("errors_run") or []
    msg = ""
    if errs:
        msg = (errs[0].get("message") or "")[:160]
    print("%s %s %s %s" % (uid, st, job.get("title"), msg))
