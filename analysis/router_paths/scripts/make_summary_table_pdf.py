#!/usr/bin/env python3
"""Per dataset x picker summary table as a PDF, in the style of cryoPPP.pdf.

Sources
  dataset rows      copied from cryoPPP.pdf (protein, kDa, micrographs, defocus)
  GS-FSC            picker_2D_summary.csv  gsfsc_A (2D-route refine)
  map-model 0.143   correlations_out/per_dataset/correlations_fsc_<ds>.csv  d_fsc_model_0143
                    (map-model FSC = 0.143 crossing in A, GS-FSC-filtered map; phenix.mtriage)
  after Select 2D   picker_2D_summary.csv  after_select_2D
  duplicates        picker_2D_summary.csv  duplicates_removed_2D (extracted - after 2D class:
                    picks 2D classification removes as closer than 20 A; edge losses excluded)
  B-factor          picker_2D_summary.csv  B_tightmask (ResLog, B = 2/slope)
  multi-class       particles in the heterogeneous-refinement class whose refine reaches the
                    better GS-FSC (multiclass_reslog_manifest.json)
Best value per dataset is underlined (ties at displayed precision all underlined):
lowest resolution / map-model FSC / B-factor, most particles; duplicates not ranked.

Writes cryoPPP_summary.pdf and cryoPPP_summary.csv. Run with .venv/bin/python.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
OUT_PDF = ROOT / "cryoPPP_summary.pdf"
OUT_CSV = ROOT / "cryoPPP_summary.csv"

FONT_DIR = Path("/usr/share/fonts/liberation-sans")  # metric-compatible with Arial
pdfmetrics.registerFont(TTFont("Sans", str(FONT_DIR / "LiberationSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("Sans-Bold", str(FONT_DIR / "LiberationSans-Bold.ttf")))

DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
INFO = {  # from cryoPPP.pdf
    "Protein Name": ["β-\ngalactosidase", "HCN1 ion\nchannel", "NOMPC ion\nchannel",
                     "Integrin α-v β-8\ncomplex", "Urease", "Influenza\nHaemaglutinin",
                     "NTCO bile acid\ntransporter"],
    "Molecular Weight (kDa)": ["450", "299", "779", "245", "1042", "192", "89"],
    "No. of micrographs": ["84", "300", "295", "295", "300", "300", "305"],
    "Defocus range (μm)": ["-5.0 to -1.4", "-3.3 to -1.5", "-3.3 to -1.4", "-2.5 to -0.9",
                           "-0.5 to -0.2", "-3.0 to -1.1", "-1.6 to -0.8"],
}


def two_sig(x: float) -> str:
    return f"{x:.1f}" if x < 10 else f"{round(x):d}"


def thousands(x: float) -> str:
    return f"{round(x):,d}"


def job(uid: str) -> dict:
    return json.loads((PROJ / uid / "job.json").read_text())


def out_count(uid: str, group: str) -> int:
    for g in job(uid)["output_result_groups"]:
        if g["name"] == group:
            n = g["num_items"]
            return int(n[-1] if isinstance(n, list) else n)
    raise KeyError(f"{uid}.{group}")


def gsfsc(uid: str) -> float:
    for g in job(uid)["output_result_groups"]:
        if g["name"] == "volume":
            return float(g["latest_summary_stats"]["fsc_info_best"]["radwn_final_A"])
    raise KeyError(uid)


def collect() -> dict:
    summ = {(r["dataset"], r["picker"]): r for r in csv.DictReader(open(ROOT / "picker_2D_summary.csv"))}
    mfsc = {}
    for ds in DATASETS:
        path = ROOT / "correlations_out" / "per_dataset" / f"correlations_fsc_{ds}.csv"
        for r in csv.DictReader(open(path)):
            mfsc[(ds, r["picker"])] = float(r["d_fsc_model_0143"])
    mc = json.loads((ROOT / "multiclass_reslog_manifest.json").read_text())
    data = {}
    for ds in DATASETS:
        for p, _ in PICKERS:
            s, m = summ[(ds, p)], mc[f"{ds}_{p}"]
            classes = [(gsfsc(m[f"refine_class{k}"]), out_count(m["hetero"], f"particles_class_{k}"), k)
                       for k in (0, 1)]
            best = min(classes)
            data[(ds, p)] = {
                "gsfsc_A": float(s["gsfsc_A"]),
                "map_model_fsc0143_A": mfsc[(ds, p)],
                "after_select_2D": int(s["after_select_2D"]),
                "duplicates_removed": int(s["duplicates_removed_2D"]),
                "B_factor": float(s["B_tightmask"]),
                "multiclass_particles": best[1],
                "multiclass_class": best[2],
                "multiclass_gsfsc_A": best[0],
                "refine_job": s["refine_job"],
                "hetero_job": m["hetero"],
            }
    return data


# (label, key, formatter, best: min | max | None)
GROUPS = [
    ("Resolution\nGSFSC (Å)", "gsfsc_A", two_sig, "min"),
    ("Map-model CC\n(0.143) (Å)", "map_model_fsc0143_A", two_sig, "min"),
    ("No. of particles\nafter Select 2D", "after_select_2D", thousands, "max"),
    ("True duplicates\nremoved", "duplicates_removed", thousands, None),
    ("B-factor (Å²)\nReslog slope", "B_factor", thousands, "min"),
    ("No. of particles\nafter multi-class\nab initio", "multiclass_particles", thousands, "max"),
]

NOTES = [
    "Resolution: GS-FSC of the 2D-classification-route refinement. Map-model CC (0.143): resolution (Å) at which the "
    "map-model FSC crosses 0.143 (phenix.mtriage),",
    "map filtered to its GS-FSC. True duplicates removed: picks dropped by 2D classification as closer than 20 Å to "
    "another pick (excludes picks lost at extraction).",
    "B-factor: ResLog (B = 2/slope of 1/d² vs ln N), tight mask. Multi-class ab initio: particles in the "
    "heterogeneous-refinement class whose refinement reaches",
    "the better GS-FSC. Underlined: best per dataset (lowest Å / B-factor, most particles).",
]

# geometry (pt), matched to cryoPPP.pdf (595.44 pt wide)
W = 595.44
RULE_X0, RULE_X1 = 33.0, 588.0
GROUP_X = 20.0
LABEL_X = 84.5
COL_X = [168.5 + 64.45 * i for i in range(7)]
HEAD_H, ROW_H, TOP, BOTTOM = 30.0, 23.5, 14.0, 70.0
FS = 8.0


def text_lines(c, x, y_mid, s, font, size, lead=None):
    lines = s.split("\n")
    lead = lead or size * 0.95
    y0 = y_mid + (len(lines) - 1) * lead / 2 - size * 0.35
    for i, line in enumerate(lines):
        c.setFont(font, size)
        c.drawCentredString(x, y0 - i * lead, line)


def underline(c, x, y_mid, s, size):
    w = pdfmetrics.stringWidth(s, "Sans", size)
    y = y_mid - size * 0.35 - 1.3
    c.setLineWidth(0.45)
    c.line(x - w / 2, y, x + w / 2, y)


def draw(data: dict) -> None:
    n_rows = len(GROUPS) * len(PICKERS)
    H = TOP + HEAD_H * (1 + len(INFO)) + ROW_H * n_rows + BOTTOM
    c = canvas.Canvas(str(OUT_PDF), pagesize=(W, H))
    c.setTitle("cryoPPP picker summary")
    c.setStrokeColorRGB(0.136, 0.121, 0.124)
    c.setFillColorRGB(0.136, 0.121, 0.124)
    y = H - TOP

    def rule(yy):
        c.setLineWidth(0.6)
        c.line(RULE_X0, yy, RULE_X1, yy)

    # header block
    mid = y - HEAD_H / 2
    text_lines(c, LABEL_X, mid, "EMPIAR ID", "Sans-Bold", FS)
    for x, ds in zip(COL_X, DATASETS):
        text_lines(c, x, mid, ds, "Sans-Bold", FS)
    y -= HEAD_H
    rule(y)
    for label, vals in INFO.items():
        mid = y - HEAD_H / 2
        text_lines(c, LABEL_X, mid, label, "Sans-Bold", FS)
        for x, v in zip(COL_X, vals):
            text_lines(c, x, mid, v, "Sans", FS if "\n" not in v else 7.2, lead=7.0)
        y -= HEAD_H
        rule(y)

    for glabel, key, fmt, best in GROUPS:
        g_top = y
        shown = {(ds, p): fmt(data[(ds, p)][key]) for ds in DATASETS for p, _ in PICKERS}
        winners = set()
        if best:
            for ds in DATASETS:
                vals = {p: float(shown[(ds, p)].replace(",", "")) for p, _ in PICKERS}
                target = (min if best == "min" else max)(vals.values())
                winners |= {(ds, p) for p, v in vals.items() if v == target}
        for p, pname in PICKERS:
            mid = y - ROW_H / 2
            text_lines(c, LABEL_X, mid, pname, "Sans-Bold", FS)
            for x, ds in zip(COL_X, DATASETS):
                s = shown[(ds, p)]
                text_lines(c, x, mid, s, "Sans", FS)
                if (ds, p) in winners:
                    underline(c, x, mid, s, FS)
            y -= ROW_H
        # rotated group label
        c.saveState()
        c.translate(GROUP_X, (g_top + y) / 2)
        c.rotate(90)
        lines = glabel.split("\n")
        lead = 7.6
        for i, line in enumerate(lines):
            c.setFont("Sans", 7.2)
            c.drawCentredString(0, (len(lines) - 1) * lead / 2 - i * lead - 2.5, line)
        c.restoreState()
        rule(y)

    notes = NOTES
    c.setFont("Sans", 5.6)
    for i, line in enumerate(notes):
        c.drawString(RULE_X0, y - 14 - i * 7.2, line)
    c.save()


def main() -> None:
    data = collect()
    fields = ["dataset", "picker", "refine_job", "gsfsc_A", "map_model_fsc0143_A", "after_select_2D",
              "duplicates_removed", "B_factor", "hetero_job", "multiclass_class", "multiclass_gsfsc_A",
              "multiclass_particles"]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for ds in DATASETS:
            for p, _ in PICKERS:
                w.writerow({"dataset": ds, "picker": p, **data[(ds, p)]})
    draw(data)
    print(f"wrote {OUT_PDF} and {OUT_CSV}")


if __name__ == "__main__":
    main()
