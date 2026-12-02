#!/usr/bin/env python3
"""Map-model FSC on UNFILTERED picker maps (average of the two CryoSPARC half maps).

The existing map-model FSC (score_fsc.py) runs phenix.mtriage on aligned/full/<name>.mrc, which is CryoSPARC's
volume_map.mrc - already FSC-filtered by CryoSPARC at the GS-FSC, so every curve is cut off there. Here:
  1. re-derive the rigid pose exactly as score_map_correlations.py --gsfsc does (global_fit + local_refine of the
     filtered map against the EMDB map, the hand recorded in aligned/per_dataset/aligned_<ds>.csv only);
     check: the re-posed filtered map must match the existing aligned/full map (CC reported, should be ~1);
  2. apply that pose to (half_A + half_B) / 2 and write it on the EMDB grid;
  3. phenix.mtriage (same call as score_fsc.map_model_fsc, resolution = GS-FSC) -> masked/unmasked map-model FSC.
Writes v2_scoring/unfiltered/{maps,poses,mtriage}/ and unfiltered/per_dataset/unfiltered_<ds>.csv.
Does not touch any existing table or figure input. Needs `module load phenix`.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_map_correlations as fit  # noqa: E402
import score_fsc  # noqa: E402

ROOT = fit.ROOT
S = ROOT / "v2_scoring"


def half_paths(filtered: Path) -> tuple[Path, Path]:
    a = filtered.with_name(filtered.name.replace("_volume_map.mrc", "_volume_map_half_A.mrc"))
    b = filtered.with_name(filtered.name.replace("_volume_map.mrc", "_volume_map_half_B.mrc"))
    if not (a.exists() and b.exists()):
        raise RuntimeError(f"missing half maps next to {filtered}")
    return a, b


def mtriage_curves(work: Path) -> dict:
    out = {}
    for k in ("masked", "unmasked"):
        f = work / f"fsc_model.{k}.mtriage.log"
        if f.exists():
            out[k] = np.loadtxt(f)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--jobs", default=str(S / "v2_job_reference.csv"))
    ap.add_argument("--out", default=str(S / "unfiltered"))
    ap.add_argument("--scoring-root", default=str(S), help="dir holding aligned/ from score_map_correlations")
    a = ap.parse_args()
    out = Path(a.out)
    for d in ("maps", "poses", "mtriage", "curves", "per_dataset"):
        (out / d).mkdir(parents=True, exist_ok=True)

    ref = next(r for r in csv.DictReader((ROOT / "dataset_reference.csv").open()) if r["EMPIAR"] == a.dataset)
    emd = fit.load_volume(fit.REFS / f"emd_{ref['EMD']}.map")
    R = Path(a.scoring_root)
    mask = fit.load_volume(R / "aligned" / "full" / f"{a.dataset}_mask.mrc").data
    model = score_fsc.model_path(ref["PDB"])
    hands = {(r["picker"], r["job"]): r["hand"] == "flipped"
             for r in csv.DictReader((R / "aligned" / "per_dataset" / f"aligned_{a.dataset}.csv").open())}
    pm = S / "v2_phenix_cc_per_map.csv"
    old = {(r["dataset"], r["job"]): r for r in csv.DictReader(pm.open())} if R == S else {}
    jobs = [r for r in csv.DictReader(open(a.jobs)) if r["dataset"] == a.dataset]

    rows = []
    csv_path = out / "per_dataset" / f"unfiltered_{a.dataset}.csv"
    for r in jobs:
        job = int(r["job"])
        name = f"{a.dataset}_{r['picker']}_J{job}"
        gsfsc, _ = fit.job_stats(job)
        mirror = hands[(r["picker"], str(job))]
        filtered = fit.find_filtered_map(job)
        mov = fit.load_volume(filtered)
        pose = fit.global_fit(emd, mov, gsfsc, hands=(mirror,))[mirror]
        pose = fit.local_refine(emd, mov, pose, mask, gsfsc)
        # 1. pose check against the map that was scored before
        re_full = fit.resample_pose(mov, emd, pose)
        prev = fit.load_volume(R / "aligned" / "full" / f"{name}.mrc").data
        pose_check = float(fit.weighted_cc(prev, re_full, mask))
        # 2. unfiltered = half-map average, same pose
        ha, hb = half_paths(filtered)
        A, B = fit.load_volume(ha), fit.load_volume(hb)
        half = fit.Volume((A.data + B.data) / 2.0, A.apix.copy(), A.origin.copy())
        placed = fit.resample_pose(half, emd, pose)
        aligned = out / "maps" / f"{name}.mrc"
        fit.write_volume(aligned, placed, emd)
        (out / "poses" / f"{name}.json").write_text(json.dumps(
            {"R": pose["R"].tolist(), "t": list(map(float, pose["t"])), "com": list(map(float, pose["com"])),
             "mirror": bool(mirror), "gsfsc": gsfsc, "pose_check_cc": pose_check, "filtered_map": str(filtered),
             "half_maps": [str(ha), str(hb)]}, indent=1))
        # 3. mtriage on the unfiltered map
        work = out / "mtriage" / name
        res = score_fsc.map_model_fsc(aligned, model, work, gsfsc)
        cur = mtriage_curves(work)
        np.savez(out / "curves" / f"{name}.npz", **{f"model_{k}": v for k, v in cur.items()})
        o = old.get((a.dataset, str(job)), {})
        row = {"dataset": a.dataset, "picker": r["picker_name"], "replicate": r["replicate"], "job": job,
               "gsfsc_A": round(gsfsc, 3), "hand": "flipped" if mirror else "original",
               "ambiguous": o.get("ambiguous", ""), "pose_check_cc": round(pose_check, 4),
               "d_fsc_model_0143_filtered": o.get("d_fsc_model_0143", ""),
               "d_fsc_model_0143_unfiltered": res["d_fsc_model_0143"],
               "d_fsc_model_05_unfiltered": res["d_fsc_model_05"],
               "d_fsc_model_05_unmasked_unfiltered": res["d_fsc_model_05_unmasked"]}
        rows.append(row)
        print(row, flush=True)
        with csv_path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"wrote {csv_path} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
