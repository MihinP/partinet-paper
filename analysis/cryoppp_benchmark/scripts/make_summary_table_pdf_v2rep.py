#!/usr/bin/env python3
"""cryoPPP.pdf-style table for the v2 replicate re-processing (mean ± SD over 3 replicates).

Pipeline per picker (v2 workspaces W8-W14): import -> Remove Duplicates -> extract (unbinned) ->
3x (ab initio K=2 -> heterogeneous refinement K=2 -> homogeneous refinement of each class); per replicate the
class containing the target complex (user-marked, v2_scoring/good_class_marking.csv) is reported. PartiNet = current PartiNet (partinet_v2 trees).
Datasets: all 7 CryoPPP sets (10345 and 10389 flagged in the footnotes).

Sources
  duplicates removed         <ds>_v2_summary.csv  duplicates_rejected (Remove Duplicates, per-dataset min. separation)
  extracted particles        <ds>_v2_summary.csv  extracted
  GS-FSC, best-class N       v2_scoring/v2_phenix_cc_stats.csv  gsfsc_A_*, particles_* (marked classes)
  map-model FSC 0.143        v2_scoring/v2_phenix_cc_stats.csv  d_fsc_model_0143 (phenix.mtriage, masked,
                             map low-passed to its GS-FSC, rigid-fitted to the EMDB map)
  map-model CC               v2_scoring/v2_phenix_cc_common_stats.csv  phenix_cc_mask (phenix.map_model_cc
                             at a common resolution per dataset = worst GS-FSC of its 15 maps)
  ambiguous hand flag        v2_scoring/v2_phenix_cc_stats.csv  ambiguous
Best mean per dataset underlined. Writes cryoPPP_v2_replicates.pdf / .csv. Run with .venv/bin/python -I.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_summary_table_pdf as base  # noqa: E402  (fonts, INFO, text_lines, underline)

ROOT = base.ROOT
S = ROOT / "v2_scoring"
OUT_PDF = ROOT / "cryoPPP_v2_replicates.pdf"
OUT_CSV = ROOT / "cryoPPP_v2_replicates.csv"
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet_v2", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
SHOW_NOTES = False   # user 2026-11-24: no footnotes, superscripts or † marks (NOTES kept for reference)
FLAG_DS = {"10345": "a", "10389": "b", "11056": "c"} if SHOW_NOTES else {}


def rd(path):
    return list(csv.DictReader(open(path)))


def rmdup_dist() -> dict:
    """dataset -> Remove Duplicates minimum separation (Å), read from the v2 rmdup jobs; must be one value per dataset."""
    import json
    out = {}
    for jp in base.PROJ.glob("J*/job.json"):
        d = json.loads(jp.read_text())
        if d["job_type"] != "remove_duplicate_particles" or d.get("deleted"):
            continue
        ds, pk = d["title"].split()[0].replace("_v2", ""), d["title"].split()[1]
        if ds in DATASETS and pk in dict(PICKERS):
            out.setdefault(ds, set()).add(d["params_spec"]["min_dist_A"]["value"])
    assert set(out) == set(DATASETS) and all(len(v) == 1 for v in out.values()), out
    return {ds: int(next(iter(v))) for ds, v in out.items()}


def collect() -> dict:
    sc = {(r["dataset"], r["picker"]): r for r in rd(S / "v2_phenix_cc_stats.csv")}
    cc = {(r["dataset"], r["picker"]): r for r in rd(S / "v2_phenix_cc_common_stats.csv")}
    rl = {(r["dataset"], r["picker"]): r for r in rd(S / "reslog" / "v2_reslog_stats.csv")}  # collect_v2_reslog.py
    data = {}
    for ds in DATASETS:
        summ = [r for r in rd(ROOT / f"{ds}_v2_summary.csv") if r["extracted"]]
        ext = {r["picker"]: int(r["extracted"]) for r in summ}
        dup = {}
        for r in summ:  # Remove Duplicates output is shared by the 3 replicates
            assert dup.setdefault(r["picker"], int(r["duplicates_rejected"])) == int(r["duplicates_rejected"]), (ds, r)
        for p, _ in PICKERS:
            m, c, q = sc[(ds, p)], cc[(ds, p)], rl[(ds, p)]
            assert int(m["gsfsc_A_n"]) == 3 and int(q["n"]) == 3, (ds, p)
            data[(ds, p)] = {
                "duplicates": (dup[p], None),
                "extracted": (ext[p], None),
                "gsfsc": (float(m["gsfsc_A_mean"]), float(m["gsfsc_A_sd"])),
                "mmfsc": (float(m["d_fsc_model_0143_mean"]), float(m["d_fsc_model_0143_sd"])),
                "cc": (float(c["phenix_cc_mask_mean"]), float(c["phenix_cc_mask_sd"])),
                "particles": (float(m["particles_mean"]), float(m["particles_sd"])),
                "common_res": float(c["common_res_A"]),
                # ResLog, tight mask: fitted resolution at N = 10,000 particles and B = 2/slope (1/d^2 vs ln N)
                "rl_res10k": (float(q["res_fit_N10k_tightmask_mean"]), float(q["res_fit_N10k_tightmask_sd"])),
                "rl_b": (float(q["B_tightmask_mean"]), float(q["B_tightmask_sd"])),
                "ambiguous": "yes" in m["ambiguous"],
            }
    return data


def f_res(v):  # user style: one decimal, e.g. 5.7 ± 0.1; SD that rounds to 0.0 shown as 0.1 (user 2026-11-24)
    sd = f"{v[1]:.1f}"
    return f"{v[0]:.1f} ± {'0.1' if sd == '0.0' else sd}"


f_cc = f_res


def f_n(v):
    return f"{round(v[0]):,d}" if v[1] is None else f"{round(v[0]):,d} ± {round(v[1]):,d}"


def reference_rows() -> dict:
    """dataset -> (EMDB map vs reference model FSC 0.143, CC_mask at the common resolution)."""
    p = S / "reference_pair_scores.csv"
    return {r["dataset"]: (float(r["ref_fsc_model_0143_A"]), float(r["ref_cc_mask"])) for r in rd(p)} \
        if p.is_file() else {}


REF_LABELS = ["Reference map–model\nFSC (0.143) (Å)", "Reference map–model\nCC (common res.)"]

# (label, key, formatter, best); key "REF" = the two per-dataset reference rows
GROUPS = [
    ("No. of duplicate\nparticles removed", "duplicates", f_n, None),
    ("No. of particles\nextracted", "extracted", f_n, None),
    ("No. of particles\nbest class", "particles", f_n, "max"),
    ("Resolution\nGS-FSC (Å)", "gsfsc", f_res, "min"),
    ("ResLog resolution at\n10,000 particles (Å)", "rl_res10k", f_res, "min"),
    ("ResLog\nB-factor (Å²)", "rl_b", f_n, "min"),
    (None, "REF", None, None),
    ("Map-model FSC\n(0.143) (Å)", "mmfsc", f_res, "min"),
    ("Map-model CC\n(common res.)", "cc", f_cc, "max"),
]

NOTES = [
    "Mean ± SD over 3 replicates (ab initio K=2 → heterogeneous refinement K=2 → homogeneous refinement per class; the class "
    "containing the target complex, chosen by visual inspection; different random seeds).",
    "PartiNet: current release. Extracted: particles after Remove Duplicates and unbinned extraction (shared by the 3 replicates). Map-model FSC (0.143): "
    "resolution where the masked map-model FSC crosses 0.143",
    "(phenix.mtriage; map rigid-fitted to the EMDB map and low-passed to its GS-FSC). Map-model CC: phenix.map_model_cc CC_mask at one "
    "resolution per dataset (worst GS-FSC",
    "of its 15 maps: {res}).",
    "Reference map–model: deposited EMDB map vs reference PDB model with the same tools (mtriage FSC 0.143 on the unfiltered map; "
    "CC_mask at the common resolution) = attainable ceiling.",
    "† hand of the fit ambiguous in ≥1 replicate. Underlined: best mean per dataset (ties at the displayed precision all underlined).",
    "a 10345: about half of PartiNet's picks are a smaller object (~1/3 of the complex volume) that the other pickers do not pick; "
    "the K=2 classification does not fully separate it from the complex.",
    "b 10389: CryoTransformer's 3.9 Å is reproduced with a soft static mask; PartiNet's particles largely overlap it "
    "(94% at the same positions) but refine to 8.8-14 Å (unexplained).",
    "c 11056: picker maps (7-9 Å, 89 kDa transporter in micelle) fit the EMDB map with an ambiguous hand in nearly every "
    "replicate; map-model values unreliable.",
]

W = base.W
RULE_X0, RULE_X1 = 33.0, 588.0
GROUP_X = 20.0
LABEL_X = 84.5
COL_X = [168.5 + 64.45 * i for i in range(len(DATASETS))]   # cryoPPP.pdf column centres
HEAD_H, ROW_H, TOP = 30.0, 23.5, 14.0
BOTTOM = 92.0 if SHOW_NOTES else 14.0
FS = 8.0
FS_VAL = 6.8   # mean ± SD strings in 64 pt columns


def draw(data: dict) -> None:
    info_idx = [base.DATASETS.index(ds) for ds in DATASETS]
    info = {k: [v[i] for i in info_idx] for k, v in base.INFO.items()}
    rm = rmdup_dist()
    info["Duplicate removal\nmin. separation (Å)"] = [str(rm[ds]) for ds in DATASETS]
    n_rows = (len(GROUPS) - 1) * len(PICKERS)
    H = TOP + HEAD_H * (1 + len(info) + len(REF_LABELS)) + ROW_H * n_rows + BOTTOM
    ref = reference_rows()
    c = canvas.Canvas(str(OUT_PDF), pagesize=(W, H))
    c.setTitle("cryoPPP picker summary (v2 replicates)")
    c.setStrokeColorRGB(0.136, 0.121, 0.124)
    c.setFillColorRGB(0.136, 0.121, 0.124)
    y = H - TOP

    def rule(yy):
        c.setLineWidth(0.6)
        c.line(RULE_X0, yy, RULE_X1, yy)

    mid = y - HEAD_H / 2
    base.text_lines(c, LABEL_X, mid, "EMPIAR ID", "Sans-Bold", FS)
    for x, ds in zip(COL_X, DATASETS):
        base.text_lines(c, x, mid, ds, "Sans-Bold", FS)
        if ds in FLAG_DS:
            c.setFont("Sans", 6.0)
            c.drawString(x + pdfmetrics.stringWidth(ds, "Sans-Bold", FS) / 2 + 0.8, mid + 1.0, FLAG_DS[ds])
    y -= HEAD_H
    rule(y)
    for label, vals in info.items():
        mid = y - HEAD_H / 2
        base.text_lines(c, LABEL_X, mid, label, "Sans-Bold", FS)
        for x, v in zip(COL_X, vals):
            base.text_lines(c, x, mid, v, "Sans", FS if "\n" not in v else 7.2, lead=7.0)
        y -= HEAD_H
        rule(y)

    for glabel, key, fmt, best in GROUPS:
        if key == "REF":   # one value per dataset, drawn like the header info rows
            for i, label in enumerate(REF_LABELS):
                mid = y - HEAD_H / 2
                base.text_lines(c, LABEL_X, mid, label, "Sans-Bold", 7.2, lead=8.0)
                for x, ds in zip(COL_X, DATASETS):
                    s = f"{ref[ds][i]:.1f}" if ds in ref else "–"
                    base.text_lines(c, x, mid, s, "Sans", FS_VAL)
                y -= HEAD_H
                rule(y)
            continue
        g_top = y
        winners = set()
        if best:   # ties at displayed precision are all underlined
            for ds in DATASETS:
                vals = {p: float(fmt(data[(ds, p)][key]).split(" ")[0].replace(",", "")) for p, _ in PICKERS}
                target = (min if best == "min" else max)(vals.values())
                winners |= {(ds, p) for p, v in vals.items() if v == target}
        for p, pname in PICKERS:
            mid = y - ROW_H / 2
            base.text_lines(c, LABEL_X, mid, pname, "Sans-Bold", FS)
            for x, ds in zip(COL_X, DATASETS):
                d = data[(ds, p)]
                s = fmt(d[key])
                base.text_lines(c, x, mid, s, "Sans", FS_VAL)
                if SHOW_NOTES and key in ("mmfsc", "cc") and d["ambiguous"]:
                    w = pdfmetrics.stringWidth(s, "Sans", FS_VAL)
                    c.setFont("Sans", 5.5)
                    c.drawString(x + w / 2 + 0.6, mid + 0.5, "†")
                if (ds, p) in winners:
                    base.underline(c, x, mid, s, FS_VAL)
            y -= ROW_H
        c.saveState()
        c.translate(GROUP_X, (g_top + y) / 2)
        c.rotate(90)
        lines = glabel.split("\n")
        for i, line in enumerate(lines):
            c.setFont("Sans", 7.2)
            c.drawCentredString(0, (len(lines) - 1) * 7.6 / 2 - i * 7.6 - 2.5, line)
        c.restoreState()
        rule(y)

    res = ", ".join(f"{ds} {data[(ds, PICKERS[0][0])]['common_res']:.1f} Å" for ds in DATASETS)
    c.setFont("Sans", 5.6)
    for i, line in enumerate(NOTES if SHOW_NOTES else []):
        c.drawString(RULE_X0, y - 14 - i * 7.2, line.format(res=res))
    c.save()


def main() -> None:
    data = collect()
    rm = rmdup_dist()
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "picker", "rmdup_min_separation_A", "duplicates_removed", "extracted", "gsfsc_mean_A", "gsfsc_sd_A", "map_model_fsc0143_mean_A",
                    "map_model_fsc0143_sd_A", "map_model_cc_mask_mean", "map_model_cc_mask_sd", "cc_common_res_A",
                    "best_class_particles_mean", "best_class_particles_sd", "hand_ambiguous_any",
                    "reslog_res_N10k_mean_A", "reslog_res_N10k_sd_A", "reslog_B_mean_A2", "reslog_B_sd_A2"])
        for ds in DATASETS:
            for p, _ in PICKERS:
                d = data[(ds, p)]
                w.writerow([ds, p, rm[ds], d["duplicates"][0], d["extracted"][0], *d["gsfsc"], *d["mmfsc"], *d["cc"], d["common_res"],
                            round(d["particles"][0]), round(d["particles"][1]), d["ambiguous"], *d["rl_res10k"], *d["rl_b"]])
    draw(data)
    print(f"wrote {OUT_PDF} and {OUT_CSV}")


if __name__ == "__main__":
    main()
