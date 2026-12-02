# ChimeraX script: fit CT/CSGN maps to the dataset reference (both hands), apply the
# dataset pose, and render with one fixed camera per dataset.
# Usage: chimerax --nogui --offscreen --script "render_all.py <config.json> <dataset> <outdir> [only_key]"
import json
import sys
from pathlib import Path

import numpy as np
from chimerax.core.commands import run
from chimerax.geometry import rotation

cfg_path, ds, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
only = sys.argv[4] if len(sys.argv) > 4 else None
cfg = json.load(open(cfg_path))
C = cfg[ds]
outdir.mkdir(parents=True, exist_ok=True)
log = open(outdir / f"fit_log_{ds}.tsv", "a" if only else "w")

run(session, "lighting soft; lighting ambientIntensity 1.5; graphics silhouettes false; set bgColor white")


def mid(m):
    return m.id_string


def pose_place(ref):
    c = np.mean(ref.xyz_bounds(), axis=0)
    P = None
    p = C["pose"]
    if "orient_json" in p:
        iou, d, inplane = json.load(open(p["orient_json"]))["top"][0]
        d = np.array(d)
        z = np.array([0, 0, 1.0])
        ax = np.cross(d, z)
        s = np.linalg.norm(ax)
        R = rotation(ax / s if s > 1e-6 else (1, 0, 0), np.degrees(np.arctan2(s, d @ z)), center=c)
        P = rotation((0, 0, 1), inplane, center=c) * R
    else:
        from chimerax.geometry import identity
        P = identity()
        for axis, ang in p.get("turn", []):
            a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
            P = rotation(a, ang, center=c) * P
    return P


ref = run(session, f"open {C['ref']}")[0]
run(session, f"volume #{mid(ref)} step 1 sdLevel {C['ref_level']} color {cfg['colors']['ref']}")
P = pose_place(ref)


def enclosed(v, level):
    a = v.full_matrix()
    return float((a > level).sum() * np.prod(v.data.step))


def level_for_volume(v, vol):
    a = v.full_matrix().ravel()
    n = int(round(vol / np.prod(v.data.step)))
    return float(np.partition(a, a.size - n)[a.size - n])


rm = ref.full_matrix()
ref_level_abs = float(rm.mean() + C["ref_level"] * rm.std())
REF_VOL = enclosed(ref, ref_level_abs)
print("REF_VOL", REF_VOL)


# camera: fixed from the posed reference
ref.position = P
run(session, f"surface dust #{mid(ref)} size 20")
run(session, "view; view name refcam")
run(session, f"save {outdir}/{ds}_ref.png width 1200 height 1200 supersample 3 transparentBackground true")
run(session, f"volume bin #{mid(ref)} binSize 4 modelId 89")
run(session, "volume gaussian #89 sDev 3 modelId 90; close #89")
refg = session.models.list(model_id=(90,))[0]
refg.position = ref.position  # fit into the posed frame
run(session, "volume #90 sdLevel 3; hide #90 models")
run(session, f"hide #{mid(ref)} models")

for picker, band, idx, path, level in C["maps"]:
    key = f"{ds}_{picker}_{band}_{idx}"
    if only and only not in key:
        continue
    best = None
    for hand in ("orig", "flip"):
        m = run(session, f"open {path}")[0]
        if hand == "flip":
            run(session, f"volume flip #{mid(m)} modelId 50")
            run(session, f"close #{mid(m)}")
            m = session.models.list(model_id=(50,))[0]
        run(session, f"volume bin #{mid(m)} binSize 4 modelId 59")
        run(session, "volume gaussian #59 sDev 3 modelId 60; close #59")
        g = session.models.list(model_id=(60,))[0]
        run(session, "volume #60 sdLevel 3")
        fits = run(session, "fitmap #60 inMap #90 search 40 radius 15 metric correlation", log=False)
        f0 = max(fits, key=lambda f: f.correlation())
        cc = f0.correlation()
        print("FIT", key, hand, cc)
        log.write(f"{key}\t{path}\t{hand}\t{cc:.4f}\n")
        if best is None or cc > best[0]:
            if best is not None:
                run(session, f"close #{mid(best[1])}")
            m.position = refg.position * f0.transforms[0]
            best = (cc, m, hand)
        else:
            run(session, f"close #{mid(m)}")
        run(session, "close #60")
    cc, m, hand = best
    print("BEST", key, hand, cc)
    log.write(f"{key}\tBEST\t{hand}\t{cc:.4f}\n")
    log.flush()
    if isinstance(level, str) and level.startswith("ev"):
        mult = float(level.split(":")[1]) if ":" in level else 1.0
        lv = level_for_volume(m, REF_VOL * mult)
        lvl = f"level {lv}"
    else:
        lvl = f"sdLevel {level}"
    run(session, f"volume #{mid(m)} step 1 {lvl} color {cfg['colors'][picker]}")
    log.write(f"{key}\tLEVEL\t{lvl}\n")
    run(session, f"surface dust #{mid(m)} size 20")
    run(session, f"show #{mid(m)} models")
    run(session, "view refcam")
    run(session, f"save {outdir}/{key}.png width 1200 height 1200 supersample 3 transparentBackground true")
    run(session, f"close #{mid(m)}")
run(session, "exit")
