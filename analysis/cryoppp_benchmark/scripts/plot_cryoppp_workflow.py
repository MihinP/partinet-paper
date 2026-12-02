#!/usr/bin/env python3
"""Supplementary workflow figure for the CryoPPP v2 replicate comparison (P28, W8-W14).

Style matches workflows/v2 (supp_7/9/12): picker colours, stage boxes, Liberation Sans.
Every parameter printed is read from the CryoSPARC job.json files (asserted per dataset), not typed in:
  pixel size        import_micrographs psize_A
  box size          extract_micrographs_cpu_parallel box_size_pix (default 256 when unset), all 5 pickers equal
  min. separation   remove_duplicate_particles min_dist_A, all 5 pickers equal
  ab initio / hetero K, homo refine symmetry (default C1)
Writes figures/supp_cryoppp_workflow.{pdf,png,svg}. Run: .venv/bin/python -I scripts/plot_cryoppp_workflow.py
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

for f in Path("/usr/share/fonts/liberation-sans").glob("LiberationSans-*.ttf"):
    fm.fontManager.addfont(str(f))
plt.rcParams.update({"font.family": "Liberation Sans", "pdf.fonttype": 42, "svg.fonttype": "none"})

ROOT = Path(__file__).resolve().parents[1]
PROJ = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
DATASETS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
PICKERS = [("partinet_v2", "PartiNet"), ("topaz", "Topaz"), ("cryolo", "crYOLO"),
           ("cryotransformer", "CryoTransformer"), ("cryosegnet", "CryoSegNet")]
PCOL = {"PartiNet": ("#fff3cd", "#ffc107", "#856404"), "Topaz": ("#fddfff", "#9700a3", "#9700a3"),
        "crYOLO": ("#c7fdfd", "#125151", "#125151"), "CryoTransformer": ("#e7f1fa", "#6FA8DC", "#2f6a9e"),
        "CryoSegNet": ("#ececec", "#555555", "#444444")}
STAGE_FILL, STAGE_EDGE, STAGE_TEXT = "#e3f2fd", "#2196f3", "#164ea5"
MOV_FILL, MOV_EDGE, MOV_TEXT = "#d4edda", "#28a745", "#155724"
GREY, INK = "#c4c4c4", "#333333"
NAMES = {"10017": "β-galactosidase", "10081": "HCN1", "10093": "NOMPC", "10345": "Integrin αvβ8",
         "10389": "Urease", "10532": "Influenza HA", "11056": "NTCP"}
MICS = {"10017": 84, "10081": 300, "10093": 295, "10345": 295, "10389": 300, "10532": 300, "11056": 305}  # cryoPPP.pdf


def params():
    """dataset -> {psize, box, sep}; global stage params. Asserts one value per dataset."""
    per = defaultdict(lambda: defaultdict(set))
    stage = defaultdict(set)
    ctf_to_ds = {}
    jobs = {}
    for f in PROJ.glob("J*/job.json"):
        d = json.loads(f.read_text())
        if not d.get("deleted"):
            jobs[d["uid"]] = d
    for d in jobs.values():
        t = (d.get("title") or "").split()
        if len(t) < 2 or not t[0].endswith("_v2") or t[1] not in dict(PICKERS):
            continue
        ds = t[0][:-3]
        p = {k: v.get("value") for k, v in d["params_spec"].items()}
        if d["job_type"] == "extract_micrographs_cpu_parallel":
            per[ds]["box"].add(p.get("box_size_pix") or 256)
            for c in (c for g in d["input_slot_groups"] for c in g["connections"]):
                if jobs[c["job_uid"]]["job_type"] == "patch_ctf_estimation_multi":
                    ctf_to_ds[c["job_uid"]] = ds
        elif d["job_type"] == "remove_duplicate_particles":
            per[ds]["sep"].add(p["min_dist_A"])
        elif d["job_type"] == "homo_abinit":
            stage["abinit_K"].add(p.get("abinit_K"))
        elif d["job_type"] == "hetero_refine":
            stage["hetero_K"].add(len([c for g in d["input_slot_groups"] if g["name"] == "volume"
                                       for c in g["connections"]]))
        elif d["job_type"] == "homo_refine_new":
            stage["sym"].add(p.get("refine_symmetry") or "C1")
    for ctf, ds in ctf_to_ds.items():
        for c in (c for g in jobs[ctf]["input_slot_groups"] for c in g["connections"]):
            mic = jobs.get(c["job_uid"])
            if mic and mic["job_type"] == "import_micrographs":
                per[ds]["psize"].add(mic["params_spec"]["psize_A"]["value"])
    out = {}
    for ds in DATASETS:
        v = {k: per[ds][k] for k in ("box", "sep", "psize")}
        assert all(len(s) == 1 for s in v.values()), (ds, v)
        out[ds] = {k: next(iter(s)) for k, s in v.items()}
    assert all(len(s) == 1 for s in stage.values()), stage
    return out, {k: next(iter(s)) for k, s in stage.items()}


def box(ax, cx, cy, w, h, fill, edge, lw=1.4, rounded=False, ls="-"):
    style = "round,pad=0,rounding_size=0.12" if rounded else "square,pad=0"
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle=style, fc=fill, ec=edge, lw=lw, ls=ls))


def text(ax, x, y, lines, color, size=8.5):
    """lines: list of (str, italic?)"""
    lead = size * 0.0175
    y0 = y + (len(lines) - 1) * lead / 2
    for i, (s, it) in enumerate(lines):
        ax.text(x, y0 - i * lead, s, ha="center", va="center", fontsize=size, color=color,
                style="italic" if it else "normal")


def arrow(ax, x0, y0, x1, y1, dashed=False):
    ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18",
                                                        color=GREY, lw=1.6, ls=(0, (3, 2)) if dashed else "-",
                                                        shrinkA=0, shrinkB=0))


def stage(ax, cy, title, sub=(), w=3.6, h=None):
    lines = [(title, False)] + [(s, True) for s in sub]
    h = h or 0.14 + 0.16 * len(lines)
    box(ax, 0, cy, w, h, STAGE_FILL, STAGE_EDGE)
    text(ax, 0, cy, lines, STAGE_TEXT)
    return cy - h / 2, cy + h / 2


def main():
    per, st = params()
    W, H = 7.4, 9.6
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(-W / 2, W / 2); ax.set_ylim(0, H); ax.axis("off")

    # micrographs -> CTF
    y = 9.15
    box(ax, -1.05, y, 1.75, 0.55, MOV_FILL, MOV_EDGE)
    text(ax, -1.05, y, [("CryoPPP micrographs", False), ("7 EMPIAR datasets", True)], MOV_TEXT, 8.5)
    arrow(ax, -0.12, y, 0.12, y)
    box(ax, 1.05, y, 1.75, 0.55, STAGE_FILL, STAGE_EDGE)
    text(ax, 1.05, y, [("Import Micrographs", False), ("Patch CTF", False)], STAGE_TEXT, 8.5)

    # fan out to pickers
    xs = [-2.92 + 1.46 * i for i in range(5)]
    yb, ybar = 8.25, 8.68
    ax.plot([1.05, 1.05], [y - 0.275, ybar], color=GREY, lw=1.6, ls=(0, (3, 2)))
    ax.plot([xs[0], xs[-1]], [ybar, ybar], color=GREY, lw=1.6, ls=(0, (3, 2)))
    for x, (_, name) in zip(xs, PICKERS):
        arrow(ax, x, ybar, x, yb + 0.21, dashed=True)
        fill, edge, tc = PCOL[name]
        box(ax, x, yb, 1.32, 0.42, fill, edge, lw=2.0)
        ax.text(x, yb, name, ha="center", va="center", fontsize=9 if len(name) < 12 else 8.2,
                color=tc, fontweight="bold")
    # converge
    yc = 7.80

    for x in xs:
        ax.plot([x, x], [yb - 0.21, yc], color=GREY, lw=1.6)
    ax.plot([xs[0], xs[-1]], [yc, yc], color=GREY, lw=1.6)
    seps = sorted({v["sep"] for v in per.values()}); boxes = sorted({v["box"] for v in per.values()})
    lo, hi = stage(ax, 7.42, "Import Particles", ["coordinates from each picker (pretrained models)"])
    arrow(ax, 0, yc, 0, hi)
    lo2, hi2 = stage(ax, lo - 0.42, "Remove Duplicates",
                     [f"min. separation = {seps[0]:g}–{seps[-1]:g} Å (per dataset, table)"])
    arrow(ax, 0, lo, 0, hi2)
    lo3, hi3 = stage(ax, lo2 - 0.42, "Extract From Micrographs",
                     [f"unbinned, box = {boxes[0]}–{boxes[-1]} px (per dataset, table)"])
    arrow(ax, 0, lo2, 0, hi3)

    # replicate block
    top = lo3 - 0.50
    lo4, hi4 = stage(ax, top - 0.30, "Ab Initio", [f"no. of classes = {st['abinit_K']}"])
    lo5, hi5 = stage(ax, lo4 - 0.42, "Heterogeneous Refinement", [f"no. of classes = {st['hetero_K']}"])
    lo6, hi6 = stage(ax, lo5 - 0.42, "Homogeneous Refinement", [f"each class, symmetry = {st['sym']}"])
    lo7, hi7 = stage(ax, lo6 - 0.42, "Select the class containing the target", ["visual inspection"])
    for a, b in ((lo3, hi4), (lo4, hi5), (lo5, hi6), (lo6, hi7)):
        arrow(ax, 0, a, 0, b)
    pad = 0.17
    box(ax, 0, (hi4 + 0.22 + lo7) / 2, 4.6, hi4 + 0.22 - lo7 + 2 * pad, "none", "#8a8a8a", lw=1.0, rounded=True,
        ls=(0, (4, 3)))
    ax.text(-2.12, hi4 + 0.22 + pad, "× 3 independent replicates (different random seeds)", ha="left",
            va="center", fontsize=7.8, color=INK, fontweight="bold", bbox=dict(fc="white", ec="none", pad=2))

    # evaluation
    ev = lo7 - pad - 0.55
    box(ax, 0, ev, 5.4, 0.78, MOV_FILL, MOV_EDGE)
    text(ax, 0, ev, [("Evaluation of each map (reported as mean ± SD, n = 3)", False),
                     ("GS-FSC (0.143) · ResLog (B-factor, resolution at 10,000 particles)", True),
                     ("rigid fit to the EMDB map → map-model FSC (mtriage) and CC (map_model_cc) vs PDB model", True)],
         MOV_TEXT, 8.0)
    arrow(ax, 0, lo7, 0, ev + 0.39 - 0.0)

    # dataset table
    refs = {r["EMPIAR"]: r for r in csv.DictReader((ROOT / "dataset_reference.csv").open())}
    cols = [("EMPIAR", lambda d: d), ("Sample", lambda d: NAMES[d]), ("Micrographs", lambda d: f"{MICS[d]}"),
            ("Pixel (Å)", lambda d: f"{per[d]['psize']:g}"), ("Box (px)", lambda d: f"{per[d]['box']}"),
            ("Box (Å)", lambda d: f"{per[d]['box'] * per[d]['psize']:.0f}"),
            ("Min. sep. (Å)", lambda d: f"{per[d]['sep']:g}"),
            ("EMDB", lambda d: f"EMD-{refs[d]['EMD']}"), ("PDB", lambda d: refs[d]["PDB"].upper())]
    cw = [0.62, 1.05, 0.78, 0.66, 0.62, 0.6, 0.86, 0.86, 0.5]
    x0 = -sum(cw) / 2
    ty = ev - 0.39 - 0.42
    rh = 0.205
    ax.plot([x0, -x0], [ty + rh / 2 + 0.03] * 2, color=INK, lw=0.8)
    x = x0
    for (hname, _), w in zip(cols, cw):
        ax.text(x + w / 2, ty, hname, ha="center", va="center", fontsize=7.4, fontweight="bold", color=INK)
        x += w
    ax.plot([x0, -x0], [ty - rh / 2 - 0.01] * 2, color=INK, lw=0.5)
    for i, ds in enumerate(DATASETS):
        yy = ty - (i + 1) * rh - 0.02
        x = x0
        for (_, f), w in zip(cols, cw):
            ax.text(x + w / 2, yy, f(ds), ha="center", va="center", fontsize=7.4, color=INK)
            x += w
    ax.plot([x0, -x0], [ty - 7.5 * rh - 0.04] * 2, color=INK, lw=0.8)
    if 10389 in map(int, DATASETS):
        ax.text(x0, ty - 7.5 * rh - 0.14, "10389: two micrograph sets (A, B) imported and processed together.",
                ha="left", va="top", fontsize=6.6, color="#555555")

    bottom = ty - 7.5 * rh - 0.45
    ax.set_ylim(bottom, H)
    fig.set_size_inches(W, H - bottom)
    out = ROOT / "figures" / "supp_cryoppp_workflow"
    for ext in ("pdf", "png", "svg"):
        fig.savefig(f"{out}.{ext}", dpi=300)
    print({k: per[k] for k in DATASETS}, st)
    print(f"wrote {out}.pdf/.png/.svg")


if __name__ == "__main__":
    main()
