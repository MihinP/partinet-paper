# ChimeraX: render EMDB reference + median-GS-FSC replicate per picker for one CryoPPP dataset.
# All maps are already rigid-aligned (best hand) into the EMDB frame (archive alignments/gsfsc_lowpass).
# Contour: every map at the level enclosing the reference model's molecular volume (mass x 1.21 A^3/Da).
# Usage: chimerax --nogui --offscreen --script "render_maps.py <ds> <outdir> <turns>"   turns e.g. "x:-60,y:20"
import csv, sys, json
from pathlib import Path
import numpy as np
from chimerax.core.commands import run

A = Path("/vast/projects/revisions_partinet/cryoppp_v2_replicates_20261124")
ds, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
turns = [t for t in (sys.argv[3] if len(sys.argv) > 3 else "").split(",") if t]
COL = {"ref": "#BDBDBD", "partinet_v2": "#FD7901", "cryolo": "#0E7175", "topaz": "#C35BCA",
       "cryotransformer": "#6FA8DC", "cryosegnet": "#555555"}
dref = {r["EMPIAR"]: r for r in csv.DictReader(open(A / "data/processing/dataset_reference.csv"))}[ds]
med = [r for r in csv.DictReader(open(A / "data/v2_scoring/euler_median_replicates.csv")) if r["dataset"] == ds]
pdb = A / "references" / (("6cvm_fitted" if dref["PDB"] == "6cvm" else dref["PDB"]) + ".cif")

mdl = run(session, f"open {pdb}")[0]
mass = float(mdl.atoms.elements.masses.sum())
target = mass * 1.21
run(session, f"close #{mdl.id_string}")
# lighting AFTER the model: opening an atomic structure resets lighting (re-enables depth cue)
run(session, "set bgColor white; lighting soft; lighting ambientIntensity 1.4; graphics silhouettes true width 1.2; lighting depthCue false")

def level_for(v):
    a = v.full_matrix().ravel()
    n = int(round(target / np.prod(v.data.step)))
    return float(np.partition(a, a.size - n)[a.size - n])

ref0 = run(session, f"open {A}/references/emd_{dref['EMD']}.map")[0]
# light Gaussian (sigma 1.5 A) on the reference only, to suppress solvent noise at matched-volume contour
ref = run(session, f"volume gaussian #{ref0.id_string} sDev 1.5 modelId 9")
ref = session.models.list(model_id=(9,))[0]
run(session, f"close #{ref0.id_string}")
run(session, f"volume #{ref.id_string} step 1 level {level_for(ref)} color {COL['ref']}")
run(session, "view orient; view")
for t in turns:
    ax, ang = t.split(":"); run(session, f"turn {ax} {ang}")
run(session, "view")
cam = session.main_view.camera.position
info = {"dataset": ds, "model_mass_Da": mass, "target_vol_A3": target, "maps": []}
run(session, f"surface dust #{ref.id_string} size 10")
run(session, f"save {out}/{ds}_ref.png width 900 height 900 supersample 3")
info["maps"].append({"key": "ref", "path": f"emd_{dref['EMD']}.map"})
run(session, f"close #{ref.id_string}")
for r in med:
    p = next((A / "alignments/gsfsc_lowpass").glob(f"{ds}_{r['picker']}_{r['replicate']}_J{r['job']}.mrc"))
    m = run(session, f"open {p}")[0]
    run(session, f"volume #{m.id_string} step 1 level {level_for(m)} color {COL[r['picker']]}")
    run(session, f"surface dust #{m.id_string} size 10")
    session.main_view.camera.position = cam
    run(session, f"save {out}/{ds}_{r['picker']}.png width 900 height 900 supersample 3")
    info["maps"].append({"key": r["picker"], "path": p.name, "replicate": r["replicate"], "job": r["job"],
                         "gsfsc_A": float(r["gsfsc_A"]), "particles": int(r["n_particles"])})
    run(session, f"close #{m.id_string}")
json.dump(info, open(out / f"{ds}_info.json", "w"), indent=1)
run(session, "exit")
