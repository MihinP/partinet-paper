#!/usr/bin/env python3
"""Read-only probe of P25 event logs / GridFS images for one job. Run via run_on_master.sh."""
import sys

import gridfs
import pymongo

sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import database_management  # noqa: E402,F401

PORT = 39001
job = sys.argv[1] if len(sys.argv) > 1 else "J379"
db = pymongo.MongoClient(f"mongodb://localhost:{PORT}", directConnection=True)["meteor"]
doc = db.jobs.find_one({"project_uid": "P25", "uid": job})
print("job doc:", bool(doc), doc and doc.get("title"), doc and doc.get("completed_at"))
if doc:
    for g in doc.get("output_result_groups", []):
        if g["name"] == "volume":
            print("volume summary keys:", list((g.get("latest_summary_stats") or {}).keys()))
ev = list(db.events.find({"project_uid": "P25", "job_uid": job, "imgfiles": {"$exists": True, "$ne": []}},
                         {"text": 1, "imgfiles": 1, "created_at": 1}))
print("events with images:", len(ev))
fs = gridfs.GridFS(db)
for e in ev:
    ids = [f.get("fileid") for f in e["imgfiles"]]
    ok = [bool(fs.exists(i)) if i else None for i in ids]
    print(repr(e.get("text", ""))[:90], [f.get("filename") for f in e["imgfiles"]][:4], ok[:4])
