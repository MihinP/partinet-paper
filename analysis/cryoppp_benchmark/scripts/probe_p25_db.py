#!/usr/bin/env python3
"""Read-only probe: does the CryoSPARC database still hold the September P25 CryoSegNet /
CryoTransformer refine jobs (job docs, GS-FSC, event-log images)? Run via run_on_master.sh."""
import os
import sys

sys.path.insert(0, "/opt/cryosparc_master")
from cryosparc_compute import client  # noqa: E402

REFINES = ["J379", "J385", "J391", "J397", "J403", "J409", "J419",
           "J425", "J431", "J437", "J443", "J449", "J455", "J465"]
cli = client.CommandClient(host="localhost", port=39102)
for p in cli.list_projects():
    print("project", p.get("uid"), p.get("title"), "detached" if p.get("detached") else "",
          "archived" if p.get("archived") else "", "deleted" if p.get("deleted") else "", p.get("project_dir"))
for puid in ("P25",):
    try:
        print(puid, cli.get_project(puid).get("project_dir"))
    except Exception as e:  # noqa: BLE001
        print(puid, "get_project failed:", e)
        continue
    for j in REFINES:
        try:
            d = cli.get_job(puid, j, "title", "status", "completed_at", "output_result_groups")
            v = next((g["latest_summary_stats"].get("fsc_info_best", {}).get("radwn_final_A")
                      for g in d.get("output_result_groups", []) if g["name"] == "volume"), None)
            print(puid, j, d.get("title"), d.get("status"), d.get("completed_at"), "gsfsc", v)
        except Exception as e:  # noqa: BLE001
            print(puid, j, "ERR", e)
