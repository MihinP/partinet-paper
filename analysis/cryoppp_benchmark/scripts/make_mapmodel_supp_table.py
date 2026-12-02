#!/usr/bin/env python3
"""Per-map supplementary table: rigid alignment to the EMDB map + map-model agreement, CryoPPP v2 replicates.

One row per map (7 datasets x 5 pickers x 3 replicates = 105; user-marked class per replicate).
Sources (all already computed, nothing re-scored here):
  alignment          v2_scoring/aligned/per_dataset/aligned_<ds>.csv (score_map_correlations.py --gsfsc: global fit +
                     local refine of the CryoSPARC map against the EMDB map at the map's GS-FSC, both hands)
                     hand, hand_margin (CC winner - CC other hand), cc_map (fit CC to EMDB inside the dataset mask)
  pose               v2_scoring/unfiltered/poses/<name>.json (same fit re-derived; pose_check_cc = CC of the re-posed
                     map vs the scored aligned map, 1.0 for all 105). Transform moving -> EMDB frame:
                     p = com + t + R @ M @ (x - com), M = diag(-1,1,1) if hand flipped else I.
                     Reported: rotation angle of R, axis, ZYZ Euler angles (scipy, extrinsic lower-case 'zyz'), t.
  map-model CC       v2_scoring/v2_phenix_cc_per_map.csv (phenix.map_model_cc at each map's GS-FSC) and
                     v2_scoring/v2_phenix_cc_common_per_map.csv (at the dataset's common resolution = worst GS-FSC)
  map-model FSC      v2_scoring/v2_phenix_cc_per_map.csv (phenix.mtriage on the CryoSPARC filtered map, masked) and
                     v2_scoring/unfiltered/per_dataset/unfiltered_<ds>.csv (half-map average; CSV only)
Writes supp_mapmodel_alignment_v2.csv (all columns) and supp_mapmodel_alignment_v2.pdf (selected columns, no notes).
Run with .venv/bin/python -I scripts/make_mapmodel_supp_table.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from reportlab.pdfgen import canvas
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_summary_table_pdf as base  # noqa: E402  (registers Sans / Sans-Bold, text_lines)

ROOT = base.ROOT
S = ROOT / "v2_scoring"
OUT_CSV = ROOT / "supp_mapmodel_alignment_v2.csv"
OUT_PDF = ROOT / "supp_mapmodel_alignment_v2.pdf"
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet_v2", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
PAGES = [DATASETS[:4], DATASETS[4:]]


def rd(p):
    return list(csv.DictReader(open(p)))


def collect() -> list[dict]:
    refs = {r["EMPIAR"]: r for r in rd(ROOT / "dataset_reference.csv")}
    pm = {(r["dataset"], r["job"]): r for r in rd(S / "v2_phenix_cc_per_map.csv")}
    cm = {(r["dataset"], r["job"]): r for r in rd(S / "v2_phenix_cc_common_per_map.csv")}
    rows = []
    for ds in DATASETS:
        al = {r["job"]: r for r in rd(S / "aligned" / "per_dataset" / f"aligned_{ds}.csv")}
        un = {r["job"]: r for r in rd(S / "unfiltered" / "per_dataset" / f"unfiltered_{ds}.csv")}
        for pk, pname in PICKERS:
            mine = sorted((r for r in pm.values() if r["dataset"] == ds and r["picker"] == pk),
                          key=lambda r: r["replicate"])
            assert len(mine) == 3, (ds, pk)
            for m in mine:
                job = m["job"]
                a, u, c = al[job], un[job], cm[(ds, job)]
                name = f"{ds}_{a['picker']}_J{job}"
                pose = json.loads((S / "unfiltered" / "poses" / f"{name}.json").read_text())
                assert pose["mirror"] == (a["hand"] == "flipped"), name
                R = np.array(pose["R"]); t = np.array(pose["t"])
                rv = Rotation.from_matrix(R).as_rotvec()
                ang = float(np.degrees(np.linalg.norm(rv)))
                axis = rv / np.linalg.norm(rv) if ang > 1e-6 else np.array([0.0, 0.0, 1.0])
                eul = Rotation.from_matrix(R).as_euler("zyz", degrees=True)
                rows.append({
                    "dataset": ds, "emdb": f"EMD-{refs[ds]['EMD']}", "pdb": refs[ds]["PDB"],
                    "picker": pname, "replicate": m["replicate"], "job": f"J{job}",
                    "gsfsc_A": round(float(m["gsfsc_A"]), 2), "particles": int(m["particles"]),
                    "fit_resolution_A": round(float(a["cutoff_A"]), 2),
                    "hand": a["hand"], "hand_margin_cc": float(a["hand_margin"]), "ambiguous_hand": a["ambiguous"],
                    "rotation_deg": round(ang, 2),
                    "axis_x": round(float(axis[0]), 4), "axis_y": round(float(axis[1]), 4),
                    "axis_z": round(float(axis[2]), 4),
                    "euler_zyz_phi_deg": round(float(eul[0]), 2), "euler_zyz_theta_deg": round(float(eul[1]), 2),
                    "euler_zyz_psi_deg": round(float(eul[2]), 2),
                    "shift_x_A": round(float(t[0]), 2), "shift_y_A": round(float(t[1]), 2),
                    "shift_z_A": round(float(t[2]), 2), "shift_A": round(float(np.linalg.norm(t)), 2),
                    "rotation_centre_x_A": round(pose["com"][0], 2), "rotation_centre_y_A": round(pose["com"][1], 2),
                    "rotation_centre_z_A": round(pose["com"][2], 2),
                    "pose_check_cc": float(u["pose_check_cc"]),
                    "fit_cc_emdb": float(a["cc_map"]), "phenix_cc_map_emdb": float(m["phenix_cc_map"]),
                    "cc_model_density": float(a["cc_model"]), "cc_ceiling_emdb_vs_model": float(a["cc_ceiling"]),
                    "cc_mask_gsfsc": float(m["phenix_cc_mask"]), "cc_volume_gsfsc": float(m["phenix_cc_volume"]),
                    "cc_peaks_gsfsc": float(m["phenix_cc_peaks"]), "cc_box_gsfsc": float(m["phenix_cc_box"]),
                    "common_res_A": round(float(c["common_res_A"]), 2),
                    "cc_mask_common": float(c["phenix_cc_mask"]), "cc_volume_common": float(c["phenix_cc_volume"]),
                    "cc_peaks_common": float(c["phenix_cc_peaks"]), "cc_box_common": float(c["phenix_cc_box"]),
                    "mmfsc_05_A": float(m["d_fsc_model_05"]), "mmfsc_05_unmasked_A": float(m["d_fsc_model_05_unmasked"]),
                    "mmfsc_0143_A": float(m["d_fsc_model_0143"]),
                    "mmfsc_0143_unfiltered_A": float(u["d_fsc_model_0143_unfiltered"]),
                    "mmfsc_05_unfiltered_A": float(u["d_fsc_model_05_unfiltered"]),
                })
    assert len(rows) == 105
    return rows


# (header line 1, header line 2, key, formatter, width)
F2 = lambda v: f"{v:.2f}"  # noqa: E731
F1 = lambda v: f"{v:.1f}"  # noqa: E731
COLS = [
    ("Picker", "", "picker", str, 62),
    ("Rep", "", "replicate", str, 22),
    ("Job", "", "job", str, 32),
    ("GS-FSC", "(Å)", "gsfsc_A", F1, 34),
    ("Hand", "", "hand", str, 38),
    ("Hand", "ΔCC", "hand_margin_cc", F2, 30),
    ("Rotation", "(°)", "rotation_deg", F1, 38),
    ("Shift", "(Å)", "shift_A", F1, 32),
    ("Fit CC", "EMDB", "fit_cc_emdb", F2, 32),
    ("CC_mask", "GS-FSC", "cc_mask_gsfsc", F2, 36),
    ("CC_vol", "GS-FSC", "cc_volume_gsfsc", F2, 34),
    ("CC_peaks", "GS-FSC", "cc_peaks_gsfsc", F2, 38),
    ("CC_mask", "common", "cc_mask_common", F2, 36),
    ("FSC 0.5", "(Å)", "mmfsc_05_A", F1, 34),
    ("FSC 0.143", "(Å)", "mmfsc_0143_A", F1, 40),
]
W, H = 595.44, 841.92
X0 = 22.0
FS = 6.6
ROW_H, HEAD_H, DS_H = 9.6, 24.0, 13.0


def draw(rows: list[dict]) -> None:
    c = canvas.Canvas(str(OUT_PDF), pagesize=(W, H))
    c.setTitle("Map-model alignment and agreement, CryoPPP v2 replicates")
    ink = (0.136, 0.121, 0.124)
    xs, x = [], X0
    for col in COLS:
        xs.append(x); x += col[4]
    x_end = x
    by_ds = {ds: [r for r in rows if r["dataset"] == ds] for ds in DATASETS}

    def rule(y, w=0.6):
        c.setLineWidth(w); c.line(X0, y, x_end, y)

    for p, dss in enumerate(PAGES):
        if p:
            c.showPage()
        c.setStrokeColorRGB(*ink); c.setFillColorRGB(*ink)
        y = H - 34.0
        rule(y)
        for xi, (h1, h2, _, _, w) in zip(xs, COLS):
            cx = xi + w / 2
            c.setFont("Sans-Bold", FS)
            c.drawCentredString(cx, y - 10, h1)
            if h2:
                c.setFont("Sans", FS - 0.6); c.drawCentredString(cx, y - 18.5, h2)
        y -= HEAD_H
        rule(y)
        for ds in dss:
            r0 = by_ds[ds][0]
            c.setFont("Sans-Bold", FS)
            c.drawString(X0 + 2, y - DS_H + 4, f"EMPIAR-{ds}")
            c.setFont("Sans", FS - 0.4)
            c.drawString(X0 + 62, y - DS_H + 4, f"{r0['emdb']} / PDB {r0['pdb'].upper()}   "
                                                  f"common resolution {r0['common_res_A']:.1f} Å")
            y -= DS_H
            rule(y, 0.3)
            for i, r in enumerate(by_ds[ds]):
                if i and i % 3 == 0:
                    c.setLineWidth(0.15); c.setStrokeColorRGB(0.7, 0.7, 0.7)
                    c.line(X0, y, x_end, y); c.setStrokeColorRGB(*ink)
                yy = y - ROW_H + 2.9
                for j, (xi, (_, _, key, fmt, w)) in enumerate(zip(xs, COLS)):
                    s = fmt(r[key]) if not (key == "picker" and i % 3) else ""
                    c.setFont("Sans", FS)
                    if j == 0:
                        c.drawString(xi + 2, yy, s)
                    else:
                        c.drawCentredString(xi + w / 2, yy, s)
                y -= ROW_H
            rule(y, 0.6 if ds == dss[-1] else 0.3)
    c.save()


def main():
    rows = collect()
    with OUT_CSV.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    draw(rows)
    print(f"wrote {OUT_CSV} and {OUT_PDF} ({len(rows)} maps)")


if __name__ == "__main__":
    main()
