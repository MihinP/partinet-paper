# ChimeraX script: find the view of a reference map that best matches an old figure crop.
# Usage: chimerax --nogui --offscreen --script "orient_search.py <map> <enclose_vol_A3> <crop.png> <out.json>"
import json
import sys

import numpy as np
from PIL import Image

from chimerax.core.commands import run
from chimerax.geometry import Place, rotation

mpath, encl, crop, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
N = 64


def norm_mask(alpha):
    """bbox-crop a mask and pad to square N x N."""
    ys, xs = np.where(alpha)
    if len(xs) == 0:
        return np.zeros((N, N), bool), 1.0
    a = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape
    s = max(h, w)
    pad = np.zeros((s, s), np.uint8)
    pad[(s - h) // 2:(s - h) // 2 + h, (s - w) // 2:(s - w) // 2 + w] = a * 255
    return np.array(Image.fromarray(pad).resize((N, N), Image.BILINEAR)) > 127, h / w


tgt = np.array(Image.open(crop).convert("RGBA"))[..., 3] > 128
tmask, taspect = norm_mask(tgt)

lvl = f"sdLevel {encl[3:]}" if str(encl).startswith("sd:") else f"encloseVolume {encl}"
v = run(session, f"open {mpath}")[0]
run(session, f"volume #1 step 1 {lvl} color white")
run(session, "surface dust #1 size 15")
run(session, "lighting simple; graphics silhouettes false; view")
center = v.bounds().center()

# Fibonacci sphere view directions
n_dir = 400
i = np.arange(n_dir) + 0.5
phi = np.arccos(1 - 2 * i / n_dir)
theta = np.pi * (1 + 5 ** 0.5) * i
dirs = np.c_[np.cos(theta) * np.sin(phi), np.sin(theta) * np.sin(phi), np.cos(phi)]

best = []
for d in dirs:
    # rotation taking d -> +z (towards the camera, which looks down -z)
    z = np.array([0, 0, 1.0])
    ax = np.cross(d, z)
    s = np.linalg.norm(ax)
    ang = np.degrees(np.arctan2(s, np.dot(d, z)))
    R = rotation(ax / s if s > 1e-6 else (1, 0, 0), ang, center=center)
    v.position = R
    run(session, "view", log=False)
    img = np.array(session.main_view.image(160, 160, transparent_background=True))[..., 3] > 0
    for inplane in range(0, 360, 6):
        im2 = np.array(Image.fromarray(img.astype(np.uint8) * 255).rotate(inplane, resample=Image.BILINEAR)) > 127
        m, asp = norm_mask(im2)
        iou = (m & tmask).sum() / max((m | tmask).sum(), 1)
        best.append((float(iou), d.tolist(), inplane))
best.sort(key=lambda t: -t[0])
json.dump({"map": mpath, "crop": crop, "top": best[:20]}, open(out, "w"), indent=1)
print("BEST", best[:5])
run(session, "exit")
