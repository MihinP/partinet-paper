#!/usr/bin/env python3
"""cryoPPP.pdf-style table: PartiNet router easy/hard split on denoised micrographs.

Source: download_20261126/7_router_paths/partinet_router_easy_hard.csv (counts from the "Router paths:" line
of each detect log; denoised_micrographs_v2.pt, dy_thres 0.5). Writes partinet_router_easy_hard.pdf next to it.
Run with .venv/bin/python -I.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_summary_table_pdf as base  # noqa: E402  (fonts, text_lines)

D = base.ROOT.parent / "download_20261126" / "7_router_paths"
SRC = D / "partinet_router_easy_hard.csv"
OUT_PDF = D / "partinet_router_easy_hard.pdf"

ORDER = ["10017", "10081", "10093", "10345", "10389", "10532", "11056", "Aldolase", "TcdA1", "MORC2"]
HEADER = {"Aldolase": "Aldolase\n(10215)", "TcdA1": "TcdA1\n(10089)", "MORC2": "MORC2"}

W = base.W
RULE_X0, RULE_X1 = 33.0, 588.0
LABEL_X = 72.0
COL_X = [134.0 + 47.5 * i for i in range(len(ORDER))]
HEAD_H, ROW_H, TOP, BOTTOM = 30.0, 26.0, 14.0, 14.0
FS, FS_VAL = 8.0, 7.2
INK = (0.136, 0.121, 0.124)


def main() -> None:
    rows = {r["dataset"]: r for r in csv.DictReader(open(SRC))}
    body = [
        ("No. of micrographs", lambda r: f"{int(r['total']):,d}"),
        ("Easy path", lambda r: f"{int(r['easy']):,d}\n({float(r['easy_pct']):.1f}%)"),
        ("Hard path", lambda r: f"{int(r['hard']):,d}\n({float(r['hard_pct']):.1f}%)"),
    ]
    H = TOP + HEAD_H + ROW_H * len(body) + BOTTOM
    c = canvas.Canvas(str(OUT_PDF), pagesize=(W, H))
    c.setTitle("PartiNet router paths (denoised)")
    c.setStrokeColorRGB(*INK)
    c.setFillColorRGB(*INK)
    y = H - TOP

    def rule(yy):
        c.setLineWidth(0.6)
        c.line(RULE_X0, yy, RULE_X1, yy)

    mid = y - HEAD_H / 2
    base.text_lines(c, LABEL_X, mid, "EMPIAR ID", "Sans-Bold", FS)
    for x, ds in zip(COL_X, ORDER):
        base.text_lines(c, x, mid, HEADER.get(ds, ds), "Sans-Bold", FS, lead=8.6)
    y -= HEAD_H
    rule(y)
    for label, fmt in body:
        mid = y - ROW_H / 2
        base.text_lines(c, LABEL_X, mid, label, "Sans-Bold", FS)
        for x, ds in zip(COL_X, ORDER):
            base.text_lines(c, x, mid, fmt(rows[ds]), "Sans", FS_VAL, lead=8.2)
        y -= ROW_H
        rule(y)
    c.save()
    print(f"wrote {OUT_PDF}")


if __name__ == "__main__":
    main()
