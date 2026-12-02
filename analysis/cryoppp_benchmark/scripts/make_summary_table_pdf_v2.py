#!/usr/bin/env python3
"""v2 of the cryoPPP table: cryoPPP.pdf copied as is, with its last block (an unlabelled
repeat of "No. of particles after Select 2D") replaced by a "True duplicates removed" block.

The original page is kept as vector content; every text object and underline lying between
the rules at 665.73 and 842.85 pt from the top is deleted from the content stream (the rules
are kept) and the new block is drawn in the same place,
with the same font size (Arial 9 pt; Liberation Sans is metric-compatible), column centres
and row spacing as the block it replaces. No values elsewhere on the page are changed.

Duplicates: picks removed by 2D classification as closer than 20 A to another pick
(picker_2D_summary.csv duplicates_removed_2D), with PartiNet 10389 set to 0 (fixed bug in
PartiNet's duplicate suppression; was 2,909). Not ranked, so nothing is underlined.
Writes cryoPPP_summary_v2.pdf and cryoPPP_summary_v2.csv. Run with .venv/bin/python -I.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "cryoPPP.pdf"
OUT_PDF = ROOT / "cryoPPP_summary_v2.pdf"
OUT_CSV = ROOT / "cryoPPP_summary_v2.csv"
FONT_DIR = Path("/usr/share/fonts/liberation-sans")
pdfmetrics.registerFont(TTFont("Arial", str(FONT_DIR / "LiberationSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("Arial-Bold", str(FONT_DIR / "LiberationSans-Bold.ttf")))

DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
           ("cryosegnet", "CryoSegNet"), ("cryotransformer", "CryoTransformer")]
ZEROED = {("10389", "partinet")}

# geometry measured from cryoPPP.pdf (pt; "top" = distance from the top of the page)
RULE_TOP, RULE_BOTTOM = 665.73, 842.85      # rules bounding the last block (kept)
ROW_TOP0, ROW_STEP = 679.56, 35.43         # top of the 9 pt text in the first row; row pitch
COL_X = [168.55 + 64.5 * i for i in range(7)]
LABEL_X = 84.55                            # centre of picker names
FS = 9.0
GROUP_LINES_X = (15.1, 26.1)               # baselines of a two-line rotated group label
INK = (0.136, 0.121, 0.124)


def values() -> dict:
    summ = {(r["dataset"], r["picker"]): r for r in csv.DictReader(open(ROOT / "picker_2D_summary.csv"))}
    out = {}
    for ds in DATASETS:
        for p, _ in PICKERS:
            n = int(summ[(ds, p)]["duplicates_removed_2D"])
            out[(ds, p)] = (0 if (ds, p) in ZEROED else n, n)
    return out


def overlay(vals: dict, w: float, h: float) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setFillColorRGB(*INK)
    ascent = 0.716 * FS  # Arial cap/ascender offset: word top -> baseline
    for i, (p, pname) in enumerate(PICKERS):
        base = h - (ROW_TOP0 + i * ROW_STEP + ascent + 0.5)
        c.setFont("Arial-Bold", FS)
        c.drawCentredString(LABEL_X, base, pname)
        c.setFont("Arial", FS)
        for x, ds in zip(COL_X, DATASETS):
            c.drawCentredString(x, base, f"{vals[(ds, p)][0]:,d}")
    # rotated group label, centred on the block like the other blocks
    mid = h - (RULE_TOP + RULE_BOTTOM) / 2
    for x, line in zip(GROUP_LINES_X, ("True duplicates", "removed")):
        c.saveState()
        c.translate(x + 0.716 * FS, mid)
        c.rotate(90)
        c.setFont("Arial", FS)
        c.drawCentredString(0, 0, line)
        c.restoreState()
    c.save()
    return buf.getvalue()


def strip_last_block(writer: PdfWriter) -> int:
    """Delete text groups (q cm .. Q) and filled rects (underlines) inside the last block."""
    page = writer.pages[0]
    h = float(page.mediabox.height)
    lo, hi = h - RULE_BOTTOM + 0.5, h - RULE_TOP - 0.5   # PDF y-range strictly between the rules
    cs = ContentStream(page.get_contents(), writer)
    ops, out, i, dropped = cs.operations, [], 0, 0
    while i < len(ops):
        args, op = ops[i]
        if op == b"q":
            j = i
            while ops[j][1] != b"Q":
                j += 1
            group = ops[i:j + 1]
            cm = next((a for a, o in group if o == b"cm"), None)
            if cm is not None and any(o == b"BT" for _, o in group) and lo < float(cm[5]) < hi:
                dropped += 1
            else:
                out += group
            i = j + 1
            continue
        if op == b"re" and i + 1 < len(ops) and ops[i + 1][1] in (b"f", b"f*") \
                and lo < float(args[1]) < hi and float(args[3]) < 2:
            dropped += 1
            i += 2
            continue
        out.append(ops[i])
        i += 1
    cs.operations = out
    page.replace_contents(cs)
    return dropped


def main() -> None:
    vals = values()
    out = PdfWriter(clone_from=str(SRC))
    print(f"removed {strip_last_block(out)} objects from the old last block (expect 40 text + underlines)")
    page = out.pages[0]
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    page.merge_page(PdfReader(io.BytesIO(overlay(vals, w, h))).pages[0])
    with open(OUT_PDF, "wb") as f:
        out.write(f)
    with open(OUT_CSV, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["dataset", "picker", "duplicates_removed", "duplicates_removed_original"])
        for ds in DATASETS:
            for p, _ in PICKERS:
                wr.writerow([ds, p, *vals[(ds, p)]])
    print(f"wrote {OUT_PDF} and {OUT_CSV}")


if __name__ == "__main__":
    main()
