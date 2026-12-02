#!/usr/bin/env python3
"""Rebuild the aldolase / TcdA1 / MORC2 workflow supp figures with 5 picker columns.

Old columns (PartiNet, Topaz, crYOLO): map pixels cropped from the original PDFs
(crop_original.py), text and numbers copied from the original PDFs.
New columns (CryoTransformer, CryoSegNet): ChimeraX renders (render_all.py), counts
asserted against CryoSPARC job.json, GSFSC from */modelbuilding/cs_resolution.tsv.

Run with envs/pyem/bin/python (PIL, scipy, matplotlib).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402
from scipy import ndimage  # noqa: E402

W = Path(__file__).resolve().parents[1]
ROOT = W.parents[1]  # v2_revisions_partinet
for f in Path("/usr/share/fonts/liberation-sans").glob("LiberationSans-*.ttf"):
    fm.fontManager.addfont(str(f))
plt.rcParams.update({"font.family": "Liberation Sans", "pdf.fonttype": 42, "svg.fonttype": "none",
                     "image.composite_image": False})  # keep each map a separate object

CS = {
    "aldolase": Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-empiar-10215"),
    "tcda1": Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-EMPIAR10089/CS-empiar-10089-tcda1-cryolo"),
    "morc2": ROOT / "MORC2/CS-20231006-morc2-h3k9me3",
}
RES_TSV = {"aldolase": ROOT / "aldolase/modelbuilding/cs_resolution.tsv",
           "tcda1": ROOT / "tcda1/modelbuilding/cs_resolution.tsv",
           "morc2": ROOT / "MORC2/modelbuilding/cs_resolution.tsv"}

PICKERS = ["PartiNet", "Topaz", "crYOLO", "CryoTransformer", "CryoSegNet"]
OLD = PICKERS[:3]
# header box: (fill, stroke, text). Old three sampled from the original figure.
STYLE = {
    "PartiNet": ("#fff3cd", "#ffc107", "#856404"),
    "Topaz": ("#fddfff", "#9700a3", "#9700a3"),
    "crYOLO": ("#c7fdfd", "#125151", "#125151"),
    # new: stroke = picker colour from compute_ablation/scripts/plot_timings.py COLORS
    "CryoTransformer": ("#e7f1fa", "#6FA8DC", "#2f6a9e"),
    "CryoSegNet": ("#ececec", "#555555", "#444444"),
}
STAGE_FILL, STAGE_EDGE, STAGE_TEXT = "#e3f2fd", "#2196f3", "#164ea5"
MOV_FILL, MOV_EDGE, MOV_TEXT = "#d4edda", "#28a745", "#155724"
GREY = "#c4c4c4"
COL_DX = 165.0  # new column spacing (pt)
MARGIN = 20.0

# ---- per-dataset content -------------------------------------------------------
# new-column counts: y (pt, baseline of the original count row) -> {picker: (value, job, group)}
DATA = {
    "aldolase": dict(
        stem="supp_9_aldolase", out="supp_9_aldolase-workflow",
        counts={155: {"CryoTransformer": (449162, "J595", "imported_particles"),
                      "CryoSegNet": (386472, "J587", "imported_particles")},
                314: {"CryoTransformer": (223160, "J598", "particles_selected"),
                      "CryoSegNet": (252787, "J590", "particles_selected")},
                403: {"CryoTransformer": (165767, "J599", "particles_selected"),
                      "CryoSegNet": (45247, "J591", "particles_selected")}},
        bands={"abinit": 3, "homo": 1, "final": 1},
        final={"CryoTransformer": "J602", "CryoSegNet": "J594"},
        res_y=797, mark={"CryoTransformer": "a", "CryoSegNet": "a"},
        notes=["a  CryoTransformer and CryoSegNet: homogeneous refinement used the selected ab initio class only "
               "(Rebalance 2D discards not re-included)."],
    ),
    "tcda1": dict(
        stem="supp_7_tcdA1", out="supp_7_tcdA1-workflow",
        counts={155: {"CryoTransformer": (20495, "J494", "imported_particles"),
                      "CryoSegNet": (17145, "J493", "imported_particles")},
                487: {"CryoTransformer": (11952, "J564", "particles"),
                      "CryoSegNet": (9009, "J549", "particles")}},
        bands={"hetero": 2, "nu": 0, "final": 1},
        final={"CryoTransformer": "J564", "CryoSegNet": "J549"},
        res_y=825, mark={"CryoTransformer": "a", "CryoSegNet": "a"},
        notes=["a  CryoTransformer and CryoSegNet were not taken through Non-Uniform Refinement or Reference Based "
               "Motion Correction;",
               "    the final map is the homogeneous refinement of the best heterogeneous class "
               "(CryoTransformer after duplicate removal)."],
    ),
    "morc2": dict(
        stem="supp_12_morc2", out="supp_12_morc2-workflow",
        counts={149: {"CryoTransformer": (2525657, "J296", "imported_particles"),
                      "CryoSegNet": (465901, "J285", "imported_particles")},
                308: {"CryoTransformer": (312661, "J318", "particles_selected"),
                      "CryoSegNet": (65949, "J278", "particles_selected")}},
        bands={"abinit": 1, "homo": 1, "final": 1},
        final={"CryoTransformer": "J320", "CryoSegNet": "J283"},
        res_y=773, mark={"CryoTransformer": "a"},
        notes=["a  CryoTransformer was not taken through Non-Uniform Refinement; the final map is the homogeneous "
               "refinement",
               "    (ab initio used 143,100 of the 312,661 selected particles)."],
    ),
}


def job_count(ds, job, group):
    d = json.load(open(CS[ds] / job / "job.json"))
    return {g["name"]: g.get("num_items") for g in d["output_result_groups"]}[group]


def gsfsc(ds, job):
    with open(RES_TSV[ds]) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["cs_job"] == job:
                return float(r["gsfsc_final_A"])
    raise KeyError(job)


def read_text(stem):
    rows = []
    for line in (W / "orig" / f"{stem}.text.tsv").read_text().splitlines():
        y, x0, x1, font, size, text = line.split("\t")
        rows.append(dict(y=float(y), x0=float(x0), x1=float(x1), font=font, size=float(size),
                         text=text.replace("&#xc5;", "Å").rstrip()))
    return rows


def detect_boxes(stem):
    """Boxes (x0, y0, x1, y1 in pt) of a given fill colour in the original text-free render."""
    im = np.array(Image.open(W / "orig" / f"{stem}_notext600.png").convert("RGB")).astype(int)
    pt = 72 / 600
    out = {}
    for name, rgb in {"stage": (227, 242, 253), "movies": (212, 237, 218)}.items():
        m = (np.abs(im - np.array(rgb)).max(-1) <= 3)
        lab, n = ndimage.label(m)
        boxes = []
        for sl in ndimage.find_objects(lab):
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            if h > 150 and w > 300:
                # fill sits just inside a ~1 pt stroke
                boxes.append(((sl[1].start - 8) * pt, (sl[0].start - 8) * pt, (sl[1].stop + 8) * pt,
                              (sl[0].stop + 8) * pt))
        out[name] = sorted(boxes, key=lambda b: (b[1], b[0]))
    return out


def load_rgba(path):
    im = Image.open(path).convert("RGBA")
    b = im.getbbox()
    return im.crop(b) if b else im


def main():
    crops = list(csv.DictReader(open(W / "crops" / "crops.tsv"), delimiter="\t"))
    for ds, D in DATA.items():
        # --- verify counts against job.json
        for y, row in D["counts"].items():
            for p, (val, job, grp) in row.items():
                got = job_count(ds, job, grp)
                assert got == val, (ds, p, job, grp, got, val)
        text = read_text(D["stem"])
        boxes = detect_boxes(D["stem"])
        # old column centres from the bold header names (y of header row)
        hdr = [t for t in text if t["font"] == "Arial-BoldMT" and t["text"] in OLD]
        old_c = {t["text"]: (t["x0"] + t["x1"]) / 2 for t in hdr}
        hdr_y = hdr[0]["y"]
        mid_old = old_c["Topaz"]
        n = len(PICKERS)
        page_w = 2 * MARGIN + COL_DX * n
        new_c = {p: MARGIN + COL_DX * (i + 0.5) for i, p in enumerate(PICKERS)}
        mid_new = page_w / 2
        page_h_old = 842 if ds != "morc2" else 6746 * 72 / 600
        page_h = page_h_old + 14 * len(D["notes"]) + 16

        fig = plt.figure(figsize=(page_w / 72, page_h / 72))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, page_w)
        ax.set_ylim(page_h, 0)
        ax.axis("off")

        def col_of(x):
            return min(old_c, key=lambda p: abs(old_c[p] - x))

        def shift_center(x):
            return x - mid_old + mid_new

        # --- top boxes
        mov = boxes["movies"][0]
        stage = boxes["stage"]
        patch = stage[0]  # Patch Motion / CTF box is the first light-blue box
        for (x0, y0, x1, y1), fc, ec in [(mov, MOV_FILL, MOV_EDGE), (patch, STAGE_FILL, STAGE_EDGE)]:
            ax.add_patch(Rectangle((shift_center(x0), y0), x1 - x0, y1 - y0, fc=fc, ec=ec, lw=1.2))
        # movies -> patch arrow
        ym = (mov[1] + mov[3]) / 2
        ax.add_patch(FancyArrowPatch((shift_center(mov[2]) + 8, ym), (shift_center(patch[0]) - 4, ym),
                                     arrowstyle="-|>", mutation_scale=9, color=GREY, lw=2))
        # dashed fan-out to header boxes
        hdr_top = hdr_y - 23
        y_dash = (patch[3] + hdr_top) / 2
        ax.plot([mid_new, mid_new], [patch[3] + 2, y_dash], color=GREY, lw=2, ls=(0, (2, 1)))
        ax.plot([new_c[PICKERS[0]], new_c[PICKERS[-1]]], [y_dash, y_dash], color=GREY, lw=2, ls=(0, (2, 1)))
        for p in PICKERS:
            ax.add_patch(FancyArrowPatch((new_c[p], y_dash), (new_c[p], hdr_top - 1), arrowstyle="-|>",
                                         mutation_scale=7, color=GREY, lw=1.5, ls=(0, (2, 1))))
        # header boxes
        for p in PICKERS:
            fc, ec, tc = STYLE[p]
            bw = 112
            ax.add_patch(Rectangle((new_c[p] - bw / 2, hdr_top), bw, 36, fc=fc, ec=ec, lw=2))
            ax.text(new_c[p], hdr_top + 18, p, ha="center", va="center", fontsize=12, fontweight="bold", color=tc)

        # --- stage boxes + arrows between consecutive boxes
        stage_boxes = stage[1:]
        prev_bottom = None
        for (x0, y0, x1, y1) in stage_boxes:
            ax.add_patch(Rectangle((shift_center(x0), y0), x1 - x0, y1 - y0, fc=STAGE_FILL, ec=STAGE_EDGE, lw=1.2))
            top = y0 - 16 if prev_bottom is None or y0 - prev_bottom > 40 else prev_bottom + 2
            ax.add_patch(FancyArrowPatch((mid_new, top), (mid_new, y0 - 1), arrowstyle="-|>", mutation_scale=8,
                                         color=GREY, lw=2))
            prev_bottom = y1
        last = stage_boxes[-1]
        ax.add_patch(FancyArrowPatch((mid_new, last[3] + 2), (mid_new, last[3] + 14), arrowstyle="-|>",
                                     mutation_scale=8, color=GREY, lw=2))

        # --- text from the original
        all_boxes = [mov] + list(stage)
        for t in text:
            y = t["y"]
            xc = (t["x0"] + t["x1"]) / 2
            style = "italic" if "Italic" in t["font"] else "normal"
            weight = "bold" if "Bold" in t["font"] else "normal"
            if t["font"] == "Arial-BoldMT" and t["text"] in OLD and abs(y - hdr_y) < 2:
                continue  # header names drawn above
            in_box = any(b[0] <= xc <= b[2] and b[1] <= y <= b[3] + 2 for b in all_boxes)
            if in_box:
                color = MOV_TEXT if (mov[0] <= xc <= mov[2] and mov[1] <= y <= mov[3]) else STAGE_TEXT
                ax.text(shift_center(xc), y, t["text"], ha="center", va="baseline", fontsize=t["size"],
                        fontstyle=style, fontweight=weight, color=color)
            else:  # column text: counts / resolutions
                p = col_of(xc if "Å" not in t["text"] else t["x0"] - 40)
                ax.text(xc - old_c[p] + new_c[p], y, t["text"], ha="center", va="baseline", fontsize=t["size"],
                        fontstyle=style, fontweight=weight, color=STYLE[p][2])
        # new counts
        for y, row in D["counts"].items():
            for p, (val, _, _) in row.items():
                ax.text(new_c[p], y, f"{val:,} particles", ha="center", va="baseline", fontsize=12,
                        fontweight="bold", color=STYLE[p][2])
        # new resolutions (to the right of the final map, like the originals)
        res_old = [t for t in text if "Å" in t["text"]]
        res_dx = np.mean([t["x0"] - old_c[col_of(t["x0"] - 40)] for t in res_old])
        for p in PICKERS[3:]:
            r = gsfsc(ds, D["final"][p])
            mk = D["mark"].get(p, "")
            ax.text(new_c[p] + res_dx + 8, D["res_y"], f"{r:.1f} Å", ha="left", va="baseline", fontsize=12,
                    fontweight="bold", color=STYLE[p][2])
            if mk:
                ax.text(new_c[p] + res_dx + 39, D["res_y"] - 6, mk, ha="left", va="baseline", fontsize=8,
                        fontweight="bold", color=STYLE[p][2])

        # --- maps
        for band, nimg in D["bands"].items():
            rows = [c for c in crops if c["ds"] == ds and c["band"] == band]
            ext = 0
            for c in rows:
                p = c["picker"]
                x0, y0, w, h = (float(c[k]) for k in ("x0_pt", "y0_pt", "w_pt", "h_pt"))
                im = Image.open(W / "crops" / c["file"])
                xn = x0 - old_c[p] + new_c[p]
                # keep inside the column cell
                s = min(1.0, (COL_DX - 6) / w)
                xc = xn + w / 2
                ax.imshow(np.asarray(im), extent=(xc - w * s / 2, xc + w * s / 2, y0 + h * s, y0),
                          interpolation="lanczos", zorder=3)
            if nimg == 0:
                continue
            hs = np.array([float(c["h_pt"]) for c in rows])
            cy = np.mean([float(c["y0_pt"]) + float(c["h_pt"]) / 2 for c in rows])
            # group height in the old row; crYOLO-like offset of the map centre from the column centre
            dxs = np.array([float(c["x0_pt"]) + float(c["w_pt"]) / 2 - old_c[c["picker"]] for c in rows])
            ht = float(np.median(hs))
            dx = float(np.median(dxs))
            for p in PICKERS[3:]:
                ims = [load_rgba(W / "renders" / "maps" / f"{ds}_{p}_{band}_{i}.png") for i in range(nimg)]
                # all renders share one camera -> common pixel scale; group height = max height
                hpx = max(i.height for i in ims)
                gap = 0.12 * hpx
                wpx = sum(i.width for i in ims) + gap * (len(ims) - 1)
                s = ht / hpx
                if wpx * s > COL_DX - 6:
                    s = (COL_DX - 6) / wpx
                x = new_c[p] + dx - wpx * s / 2
                for im in ims:
                    w_, h_ = im.width * s, im.height * s
                    ax.imshow(np.asarray(im), extent=(x, x + w_, cy + h_ / 2, cy - h_ / 2),
                              interpolation="lanczos", zorder=3)
                    x += w_ + gap * s

        # --- footnotes
        y = page_h_old + 10
        for line in D["notes"]:
            ax.text(MARGIN, y, line, ha="left", va="top", fontsize=8, color="#333333")
            y += 12
        ax.set_xlim(0, page_w)
        ax.set_ylim(page_h, 0)
        outdir = W
        for ext in ("pdf", "svg", "png"):
            fig.savefig(outdir / f"{D['out']}.{ext}", dpi=300 if ext == "png" else 600)
        plt.close(fig)
        print("wrote", outdir / f"{D['out']}.pdf")


if __name__ == "__main__":
    main()
