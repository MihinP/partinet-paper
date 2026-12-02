#!/usr/bin/env python3
"""Per dataset x picker summary of the 2D-classification route -> picker_2D_summary.csv

For every 2D-route refine (from multiclass_reslog_manifest.json, which labels 10093 by the
TRUE picker), walk the job graph upstream through the particle inputs:
    refine -> abinit -> select_2D -> class_2D -> extract -> import_particles | topaz_extract
and read counts from each job's job.json (output_result_groups.num_items).
10389 is the sum of its A and B halves.

Columns
  gsfsc_A               refine GS-FSC as CryoSPARC reports it (fsc_info_best.radwn_final_A,
                        same value score_map_correlations.py uses)
  imported              particles imported (import_particles) or picked (topaz_extract)
  extracted             particles out of extraction (edge-of-micrograph picks are dropped here)
  after_2D_class        particles output by 2D classification (before Select 2D)
  import_minus_after_2D imported - after_2D_class (= edge_loss + duplicates_removed_2D)
  edge_loss             imported - extracted (picks too close to the micrograph edge to box)
  duplicates_removed_2D extracted - after_2D_class: 2D classification drops duplicates closer
                        than 20 A ("Removed N duplicate particles ..." in its log)
  after_select_2D       particles kept by Select 2D
  final_particles       particles in the 2D-route refine
  refine_box_px/psize   box and pixel size the refine actually reconstructed at; refine_binned=yes
                        means it used the bin_size_pix_small (64 px) images, so its GS-FSC is
                        capped near nyquist_A (2 x psize)
  B_*                   ResLog B-factor (B = 2/slope of 1/d^2 vs ln N_total) from
                        reslog/reslog_summary.csv (run collect_reslog.py first)
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation")
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
OUT = ROOT / "picker_2D_summary.csv"
PICKERS = ["cryolo", "topaz", "partinet", "cryosegnet", "cryotransformer"]

_cache: dict = {}


def job(uid: str) -> dict:
    if uid not in _cache:
        _cache[uid] = json.loads((PROJ / uid / "job.json").read_text())
    return _cache[uid]


def parents(uid: str, slot: str = "particles") -> list[tuple[str, str]]:
    out = []
    for g in job(uid).get("input_slot_groups") or []:
        if g["name"] == slot:
            out += [(c["job_uid"], c["group_name"]) for c in g.get("connections") or []]
    return out


def count(uid: str, group: str) -> int:
    for g in job(uid).get("output_result_groups") or []:
        if g["name"] == group:
            n = g.get("num_items")
            return int(n[-1] if isinstance(n, list) else n)
    raise KeyError(f"{uid} has no output group {group}")


def gsfsc(uid: str) -> float:
    for g in job(uid).get("output_result_groups") or []:
        if g["name"] == "volume":
            s = g.get("latest_summary_stats") or {}
            info = s.get("fsc_info_best") or s.get("fsc_info") or {}
            return float(info["radwn_final_A"])
    raise KeyError(f"{uid} has no volume GS-FSC")


def upstream_of_type(uid: str, jtype: str) -> list[tuple[str, str]]:
    """All (job, output group) of type jtype reached by following particle inputs upstream."""
    found, todo, seen = [], [uid], set()
    while todo:
        u = todo.pop()
        for p, grp in parents(u):
            if (p, grp) in seen:
                continue
            seen.add((p, grp))
            if job(p)["job_type"] == jtype:
                found.append((p, grp))
            else:
                todo.append(p)
    return sorted(found, key=lambda x: int(x[0][1:]))


def picks_source(extract: str) -> tuple[str, int]:
    """The import_particles / topaz_extract job feeding an extract, and its particle count."""
    todo = [p for p, _ in parents(extract)]
    while todo:
        u = todo.pop()
        t = job(u)["job_type"]
        if t == "import_particles":
            return u, count(u, "imported_particles")
        if t == "topaz_extract":
            return u, count(u, "particles")
        todo += [p for p, _ in parents(u)]
    raise RuntimeError(f"no picks source above {extract}")


def reslog_b() -> dict:
    path = ROOT / "reslog" / "reslog_summary.csv"
    if not path.exists():
        return {}
    return {(r["dataset"], r["picker"]): r for r in csv.DictReader(open(path)) if r["route"] == "2D"}


def main() -> None:
    manifest = json.loads((ROOT / "multiclass_reslog_manifest.json").read_text())
    bfac = reslog_b()
    rows = []
    for m in manifest.values():
        ds, picker, refine = m["dataset"], m["picker"], m["refine_2D"]
        r = {"dataset": ds, "picker": picker, "workspace": m["workspace"], "refine_job": refine}
        if job(refine).get("status") != "completed":
            r["note"] = f"refine {refine} not completed"
            rows.append(r)
            continue
        selects = upstream_of_type(refine, "select_2D")
        class2d = upstream_of_type(refine, "class_2D_new")
        extracts = upstream_of_type(refine, "extract_micrographs_cpu_parallel")
        sources = [picks_source(e) for e, _ in extracts]
        imported = sum(n for _, n in sources)
        # an extract's particle count is the same for its particles / particles_small groups
        extracted = sum(count(e, "particles") for e, _ in extracts)
        after_2d = sum(count(c, "particles") for c, _ in class2d)
        after_sel = sum(count(s, "particles_selected") for s, _ in selects)
        r.update({
            "gsfsc_A": round(gsfsc(refine), 4),
            "imported": imported,
            "extracted": extracted,
            "after_2D_class": after_2d,
            "import_minus_after_2D": imported - after_2d,
            "edge_loss": imported - extracted,
            "duplicates_removed_2D": extracted - after_2d,
            "after_select_2D": after_sel,
            "final_particles": count(refine, "particles"),
            "import_jobs": "+".join(u for u, _ in sources),
            "extract_jobs": "+".join(u for u, _ in extracts),
            "class2D_jobs": "+".join(u for u, _ in class2d),
            "select2D_jobs": "+".join(u for u, _ in selects),
        })
        vol = next(g for g in job(refine)["output_result_groups"] if g["name"] == "volume")
        info = (vol.get("latest_summary_stats") or {}).get("fsc_info_best") or {}
        box, psize = int(info["N"]), float(info["psize"])
        ex_box = int(job(extracts[0][0])["params_spec"]["box_size_pix"]["value"])
        r.update({"refine_box_px": box, "refine_psize_A": round(psize, 4),
                  "nyquist_A": round(2 * psize, 3), "refine_binned": "yes" if box < ex_box else "no"})
        b = bfac.get((ds, picker))
        r.update({
            "reslog_job": m["reslog_2D"],
            "B_tightmask": b["B_tightmask"] if b else "",
            "B_tightmask_ci95": b["B_tightmask_ci95"] if b else "",
            "B_noisesub": b["B_noisesub"] if b else "",
            "B_noisesub_ci95": b["B_noisesub_ci95"] if b else "",
        })
        r["note"] = "" if b else f"ResLog {m['reslog_2D']} not collected yet"
        rows.append(r)
    rows.sort(key=lambda x: (x["dataset"], PICKERS.index(x["picker"])))
    fields = ["dataset", "picker", "workspace", "refine_job", "gsfsc_A", "imported", "extracted",
              "after_2D_class", "import_minus_after_2D", "edge_loss", "duplicates_removed_2D",
              "after_select_2D", "final_particles", "refine_box_px", "refine_psize_A", "nyquist_A",
              "refine_binned", "reslog_job", "B_tightmask", "B_tightmask_ci95", "B_noisesub",
              "B_noisesub_ci95", "import_jobs", "extract_jobs", "class2D_jobs", "select2D_jobs", "note"]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
