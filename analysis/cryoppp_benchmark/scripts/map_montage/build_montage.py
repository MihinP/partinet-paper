"""Assemble CryoPPP map montage: rows = datasets, cols = EMDB reference + 5 pickers (median-GS-FSC replicate)."""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = Path("renders"); OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "cryoppp_map_montage")
DS = ["10017", "10081", "10093", "10345", "10389", "10532", "11056"]
COLS = [("ref", "EMDB reference"), ("partinet_v2", "PartiNet"), ("cryolo", "crYOLO"), ("topaz", "Topaz"),
        ("cryotransformer", "CryoTransformer"), ("cryosegnet", "CryoSegNet")]
COL = {"ref": "#7a7a7a", "partinet_v2": "#FD7901", "cryolo": "#0E7175", "topaz": "#C35BCA",
       "cryotransformer": "#6FA8DC", "cryosegnet": "#555555"}
EMD = {"10017": "2824", "10081": "8511", "10093": "8702", "10345": "20795", "10389": "10835", "10532": "21954", "11056": "31837"}
AMBIG = {"11056"}  # every picker map fits with ambiguous hand

def crop(im, bbox):
    y0, y1, x0, x1 = bbox
    return im[y0:y1, x0:x1]

def bbox_union(ims, pad=12):
    m = np.zeros(ims[0].shape[:2], bool)
    for im in ims:
        m |= (im[..., :3] < 0.985).any(-1)
    ys, xs = np.where(m)
    h, w = m.shape
    y0, y1, x0, x1 = max(ys.min() - pad, 0), min(ys.max() + pad, h), max(xs.min() - pad, 0), min(xs.max() + pad, w)
    s = max(y1 - y0, x1 - x0); cy, cx = (y0 + y1) // 2, (x0 + x1) // 2  # square
    y0, x0 = max(cy - s // 2, 0), max(cx - s // 2, 0)
    return y0, min(y0 + s, h), x0, min(x0 + s, w)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7})
fig, axes = plt.subplots(len(DS), len(COLS), figsize=(7.2, 1.25 * len(DS) + 0.45))
for i, ds in enumerate(DS):
    info = json.load(open(R / f"{ds}_info.json"))
    meta = {m["key"]: m for m in info["maps"]}
    ims = [plt.imread(R / f"{ds}_{k}.png") for k, _ in COLS]
    bb = bbox_union(ims)
    for j, ((k, name), im) in enumerate(zip(COLS, ims)):
        ax = axes[i, j]; ax.imshow(crop(im, bb)); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values(): s.set_visible(False)
        if i == 0: ax.set_title(name, fontsize=7.5, fontweight="bold", color=COL[k])
        if j == 0:
            ax.set_ylabel(f"EMPIAR-{ds}\nEMD-{EMD[ds]}", fontsize=7)
        else:
            m = meta[k]
            ax.text(0.5, -0.02, f"{m['gsfsc_A']:.1f} Å · {m['particles']/1000:.1f}k", transform=ax.transAxes,
                    ha="center", va="top", fontsize=6, color="#333333")
fig.subplots_adjust(left=0.08, right=0.995, top=0.965, bottom=0.025, wspace=0.03, hspace=0.18)
for ext in ("pdf", "png", "svg"):
    fig.savefig(f"{OUT}.{ext}", dpi=300)
print("wrote", OUT)
