# ChimeraX: render a map in a pose (view dir + in-plane angle) from orient json
# args: <map> <enclose_vol> <orient.json> <rank> <color> <out.png>
import json, sys
import numpy as np
from chimerax.core.commands import run
from chimerax.geometry import rotation
mpath, encl, oj, rank, color, out = sys.argv[1:7]
iou, d, inplane = json.load(open(oj))["top"][int(rank)]
lvl = f"sdLevel {encl[3:]}" if str(encl).startswith("sd:") else f"encloseVolume {encl}"
v = run(session, f"open {mpath}")[0]
run(session, f"volume #1 step 1 {lvl} color {color}")
run(session, "surface dust #1 size 15")
run(session, "lighting soft; graphics silhouettes false")
c = v.bounds().center(); d = np.array(d); z = np.array([0, 0, 1.0])
ax = np.cross(d, z); s = np.linalg.norm(ax)
R = rotation(ax / s if s > 1e-6 else (1, 0, 0), np.degrees(np.arctan2(s, d @ z)), center=c)
v.position = rotation((0, 0, 1), inplane, center=c) * R
run(session, "view")
run(session, f"save {out} width 500 height 500 supersample 3 transparentBackground true")
run(session, "exit")
