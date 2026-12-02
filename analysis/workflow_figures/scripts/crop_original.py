#!/usr/bin/env python3
"""Crop the old map renders (PartiNet / Topaz / crYOLO) out of the original workflow PDFs.

Input: orig/<name>_notext600.png (gs -sDEVICE=pngalpha -dFILTERTEXT -r600).
Output: crops/<ds>_<picker>_<band>.png (transparent bg) + crops/crops.tsv with
crop bbox in page points, so build_figure.py can keep the original scale.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

W = Path(__file__).resolve().parents[1]
DPI = 600
PICKERS = ["PartiNet", "Topaz", "crYOLO"]
# map bands (y0, y1 in px at 600 dpi), found from the content profile of each page
BANDS = {
    "aldolase": ("supp_9_aldolase", {"abinit": (3932, 4438), "homo": (4826, 5578), "final": (6153, 6907)}),
    "tcda1": ("supp_7_tcdA1", {"hetero": (3354, 3928), "nu": (4241, 5440), "final": (6392, 7005)}),
    "morc2": ("supp_12_morc2", {"abinit": (2738, 3944), "homo": (4357, 5147), "final": (5961, 6728)}),
}


def main():
    out = W / "crops"
    out.mkdir(exist_ok=True)
    rows = ["ds\tpicker\tband\tx0_pt\ty0_pt\tw_pt\th_pt\tfile"]
    for ds, (stem, bands) in BANDS.items():
        im = np.array(Image.open(W / "orig" / f"{stem}_notext600.png").convert("RGBA"))
        h, w = im.shape[:2]
        # column boundaries: thirds of the header-box centres (same layout on all pages)
        bounds = [0, int(w * 0.34), int(w * 0.66), w]
        rgb = im[..., :3].astype(int)
        # treat near-white as background
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        fg = (im[..., 3] > 0) & (rgb.min(-1) < 245)
        boxfill = (b > 230) & (b - r > 15)
        boxline = (r < 140) & (b > 200) & (b - r > 80) & (b - g > 30)
        grey = (rgb.max(-1) - rgb.min(-1) < 14) & (rgb.min(-1) > 150)
        fg &= ~(boxfill | boxline | grey)
        for band, (y0, y1) in bands.items():
            for i, picker in enumerate(PICKERS):
                x0, x1 = bounds[i], bounds[i + 1]
                m = fg[y0:y1, x0:x1]
                lab, n = ndimage.label(ndimage.binary_closing(m, iterations=3))
                sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
                keep = np.isin(lab, 1 + np.where(sizes > 4000)[0])
                ys, xs = np.where(keep)
                if len(xs) == 0:
                    print(ds, band, picker, "EMPTY", file=sys.stderr)
                    continue
                cx0, cx1, cy0, cy1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
                crop = im[y0 + cy0:y0 + cy1, x0 + cx0:x0 + cx1].copy()
                # white -> transparent (soft edge)
                c = crop[..., :3].astype(int)
                white = c.min(-1)
                alpha = np.clip((255 - white) * 255 // 10, 0, 255)
                crop[..., 3] = np.minimum(crop[..., 3], np.where(white >= 245, alpha, 255)).astype(np.uint8)
                # grey arrow stubs (#c4c4c4) caught inside the crop box
                cg = (c.max(-1) - c.min(-1) < 14) & (c.min(-1) > 150)
                crop[..., 3][cg] = 0
                f = out / f"{ds}_{picker}_{band}.png"
                Image.fromarray(crop).save(f)
                pt = 72 / DPI
                rows.append(f"{ds}\t{picker}\t{band}\t{(x0+cx0)*pt:.2f}\t{(y0+cy0)*pt:.2f}\t"
                            f"{(cx1-cx0)*pt:.2f}\t{(cy1-cy0)*pt:.2f}\t{f.name}")
    (out / "crops.tsv").write_text("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
