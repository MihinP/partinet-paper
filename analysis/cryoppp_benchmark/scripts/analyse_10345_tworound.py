#!/usr/bin/env python3
"""EMPIAR-10345 PartiNet two-round classification (user jobs, 2026-11-23/24): what is recovered and what is the
smaller species?

Lineage per replicate (first ab initio K=2 of the standard tree -> class with the complex -> ab initio K=2 ->
heterogeneous refinement K=2 -> homogeneous refinement of the complex class):
  r1 J1549.class_1 -> J1637 -> J1638.class_1 -> J1639
  r2 J1553.class_0 -> J1620 -> J1621.class_0 -> J1622
  r3 J1557.class_1 -> J1640 -> J1641.class_1 -> J1642
Smaller species: (a) the other first-round branch, homogeneously refined in the standard tree (J1551, J1556, J1559 =
the lower-GS-FSC classes the automatic rule picked); (b) the class discarded in the second-round heterogeneous
refinement (J1638 cl0, J1621 cl1, J1641 cl0).

Outputs (v2_scoring/10345_tworound/):
  maps.csv        per map: GS-FSC, particles, apparent volume (nm^3) and principal SDs (Å) of the density above a
                  common relative threshold (make_mask level on the 10 Å low-passed map)
  pairs.csv       rigid fit (both hands) at 12 Å between maps: masked CC (union mask) -> same species across replicates?
  components.csv  rigid fit of 6UJB component molmaps (Fab C6D4 = chains E+F, alpha-v = A, beta-8 = B, alpha-v/beta-8
                  = A+B, full) into each smaller-species map at 10 Å: CC within the union of both masks + volume ratio.
Reference points: Topaz best-class map J1308 and EMD-20795.
"""
import csv
import json
from itertools import combinations
from pathlib import Path
import sys

import gemmi
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_map_correlations as fit  # noqa: E402

ROOT = fit.ROOT
OUT = ROOT / "v2_scoring" / "10345_tworound"
P = fit.PROJECT
FIT_A, COMP_A = 12.0, 10.0

COMPLEX = {"r1": 1639, "r2": 1622, "r3": 1642}
SMALL_REFINE = {"r1": 1551, "r2": 1556, "r3": 1559}
SMALL_HETERO = {"r1": (1638, 0), "r2": (1621, 1), "r3": (1641, 0)}
COMPONENTS = {"Fab C6D4 (E+F)": "EF", "alpha-v (A)": "A", "beta-8 (B)": "B", "alpha-v/beta-8 (A+B)": "AB",
              "full 6UJB (A+B+E+F)": "ABEF"}   # author chain IDs (entity labels C/D are E/F here)


def hetero_volume(job: int, cls: int) -> Path:
    files = sorted((P / f"J{job}").glob(f"J{job}_class_{cls:02d}_*_volume.mrc"))
    if not files:
        raise RuntimeError(f"no class {cls} volume in J{job}")
    return files[-1]


def hetero_counts(job: int) -> dict:
    d = json.loads((P / f"J{job}" / "job.json").read_text())
    out = {}
    for g in d.get("output_result_groups", []):
        if g.get("type") == "particle" and g["name"].startswith("particles_class_"):
            out[int(g["name"].rsplit("_", 1)[1])] = g.get("num_items")
    return out


def shape(vol: fit.Volume) -> dict:
    lp = fit.lowpass_volume(vol, COMP_A)
    d = lp.data
    solvent = float(np.median(d))
    level = solvent + 0.15 * (float(np.percentile(d, 99.5)) - solvent)
    idx = np.argwhere(d > level)
    apix = float(np.mean(vol.apix))
    # keep the largest connected blob (drop specks)
    from scipy import ndimage
    lab, n = ndimage.label(d > level)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        idx = np.argwhere(lab == (int(np.argmax(sizes)) + 1))
    xyz = idx * apix
    sd = np.sqrt(np.sort(np.linalg.eigvalsh(np.cov(xyz.T)))[::-1])
    return {"volume_nm3": round(len(idx) * apix ** 3 / 1000, 1), "sd_A": [round(float(s), 1) for s in sd],
            "apix": round(apix, 3), "box": d.shape[0]}


def pair_cc(ref: fit.Volume, mov: fit.Volume, cutoff: float) -> dict:
    """Best rigid fit of mov into ref (both hands) at cutoff; CC inside the union of both masks."""
    ref_lp = fit.lowpass_volume(ref, cutoff)
    m_ref = fit.make_mask(ref_lp)
    best = None
    poses = fit.global_fit(ref, mov, cutoff, hands=(False, True))
    for mirror, pose in poses.items():
        pose = fit.local_refine(ref, mov, pose, m_ref, cutoff)
        placed = fit.resample_pose(fit.lowpass_volume(mov, cutoff), ref_lp, pose)
        m_mov = fit.make_mask(fit.Volume(placed, ref_lp.apix.copy(), ref_lp.origin.copy()))
        union = np.maximum(m_ref, m_mov)
        cc = float(fit.weighted_cc(ref_lp.data, placed, union))
        if best is None or cc > best["cc_union"]:
            best = {"cc_union": round(cc, 4), "cc_refmask": round(float(pose.get("refined_cc", np.nan)), 4),
                    "hand": "flipped" if mirror else "original"}
    return best


def component_volume(coords: np.ndarray, apix: float) -> fit.Volume:
    margin = 25.0
    lo = coords.min(0) - margin
    n = int(np.ceil((coords.max(0) - coords.min(0) + 2 * margin).max() / apix)) + 1
    tmpl = fit.Volume(np.zeros((n, n, n), np.float32), np.full(3, apix), lo.astype(np.float64))
    return fit.Volume(fit.molmap(coords, tmpl, COMP_A), tmpl.apix, tmpl.origin)


def main():
    only_comp = "--components-only" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    maps = {}
    meta = {}
    for rep, j in COMPLEX.items():
        maps[f"complex_{rep}"] = fit.load_volume(fit.find_filtered_map(j))
        g, n = fit.job_stats(j)
        meta[f"complex_{rep}"] = {"job": f"J{j}", "kind": "two-round complex", "gsfsc_A": round(g, 2), "particles": n}
    for rep, j in SMALL_REFINE.items():
        maps[f"small_refine_{rep}"] = fit.load_volume(fit.find_filtered_map(j))
        g, n = fit.job_stats(j)
        meta[f"small_refine_{rep}"] = {"job": f"J{j}", "kind": "first-round other branch (homo refine)",
                                       "gsfsc_A": round(g, 2), "particles": n}
    for rep, (j, c) in SMALL_HETERO.items():
        maps[f"small_hetero_{rep}"] = fit.load_volume(hetero_volume(j, c))
        meta[f"small_hetero_{rep}"] = {"job": f"J{j} class {c}", "kind": "second-round discarded class (hetero)",
                                       "gsfsc_A": "", "particles": hetero_counts(j).get(c)}
    maps["topaz_J1308"] = fit.load_volume(fit.find_filtered_map(1308))
    g, n = fit.job_stats(1308)
    meta["topaz_J1308"] = {"job": "J1308", "kind": "Topaz best class (reference point)", "gsfsc_A": round(g, 2),
                           "particles": n}
    maps["EMD-20795"] = fit.load_volume(fit.REFS / "emd_20795.map")
    meta["EMD-20795"] = {"job": "", "kind": "deposited map", "gsfsc_A": "", "particles": ""}

    rows = []
    for k, v in ({} if only_comp else maps).items():
        rows.append({"map": k, **meta[k], **shape(v)})
        print(rows[-1], flush=True)
    if rows:
        with (OUT / "maps.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    small = [k for k in maps if k.startswith("small_")]
    pairs = list(combinations(small, 2))
    pairs += [(f"complex_{r}", f"small_hetero_{r}") for r in COMPLEX]
    pairs += [("EMD-20795", s) for s in small]
    pairs += [("EMD-20795", f"complex_{r}") for r in COMPLEX] + [("EMD-20795", "topaz_J1308")]
    pairs += list(combinations([f"complex_{r}" for r in COMPLEX], 2))
    prow = []
    for a, b in ([] if only_comp else pairs):
        r = pair_cc(maps[a], maps[b], FIT_A)
        prow.append({"ref": a, "moving": b, **r})
        print(prow[-1], flush=True)
        with (OUT / "pairs.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(prow[0])); w.writeheader(); w.writerows(prow)

    st = gemmi.read_structure(str(fit.REFS / "6ujb.cif"))
    st.remove_ligands_and_waters(); st.remove_hydrogens()
    crow = []
    for k in small:
        apix = float(np.mean(maps[k].apix))
        vk = shape(maps[k])["volume_nm3"]
        for cname, chains in COMPONENTS.items():
            coords = np.array([a.pos.tolist() for ch in st[0] if ch.name in chains for r in ch for a in r])
            comp = component_volume(coords, apix)
            r = pair_cc(maps[k], comp, COMP_A)
            vc = shape(comp)["volume_nm3"]
            crow.append({"map": k, "component": cname, "n_atoms": len(coords), "component_volume_nm3": vc,
                         "map_volume_nm3": vk, "volume_ratio_map_over_comp": round(vk / vc, 2), **r})
            print(crow[-1], flush=True)
            with (OUT / "components.csv").open("w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(crow[0])); w.writeheader(); w.writerows(crow)
    print("done")


if __name__ == "__main__":
    main()
