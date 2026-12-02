import os, sys, inspect
assert os.environ.get("CRYOSPARC_LICENSE_ID")
sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client
cli = client.CommandClient(host="localhost", port=39102)
fn = cli.job_connect_group
print("job_connect_group", fn)
# CommandClient methods often wrap JSON-RPC; try to see doc
print("doc", getattr(fn, "__doc__", None))
# Try calling with wrong args to see error message about arity
try:
    fn()
except Exception as e:
    print("empty call error:", type(e).__name__, e)
# Also inspect make_job via a dry approach - look at source if available
import cryosparc_compute
print("cryosparc_compute", cryosparc_compute.__file__)
