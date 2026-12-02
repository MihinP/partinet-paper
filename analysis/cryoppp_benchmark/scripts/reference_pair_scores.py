#!/usr/bin/env python3
"""Reference ceiling per dataset: deposited EMDB map vs its reference PDB model.

  FSC 0.143  phenix.mtriage on the unfiltered EMDB map + model (masked map-model FSC), resolution = the model's
             reported EM resolution (from the cif); same call as score_fsc.map_model_fsc for the picker maps.
  CC_mask    phenix.map_model_cc on the EMDB map low-passed to the dataset's common resolution (the worst GS-FSC
             of its 15 picker maps, v2_scoring/common/per_dataset/common_<ds>.csv), resolution = common res;
             same settings as score_phenix_cc.py for the picker maps.
Model = references/<pdb>_fitted.cif if present (rigid-fitted into the EMDB frame), else <pdb>.cif.
Writes v2_scoring/reference_pair_scores.csv. Needs `module load phenix`.
"""
import csv
import re
import sys
from pathlib import Path

import gemmi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_map_correlations as fit  # noqa: E402
import score_fsc  # noqa: E402
import score_phenix_cc as pcc  # noqa: E402

ROOT = fit.ROOT
S = ROOT / "v2_scoring"
W = S / "reference_pair"


def model_resolution(pdb: str) -> float:
    doc = gemmi.cif.read(str(fit.REFS / f"{pdb}.cif")).sole_block()
    return float(doc.find_value("_em_3d_reconstruction.resolution"))


def main():
    rows = []
    for ds in csv.DictReader((ROOT / "dataset_reference.csv").open()):
        emp, emd, pdb = ds["EMPIAR"], ds["EMD"], ds["PDB"]
        common_csv = S / "common" / "per_dataset" / f"common_{emp}.csv"
        if not common_csv.is_file():
            print(f"{emp}: no common-resolution CSV, skipped", flush=True)
            continue
        common = float(next(csv.DictReader(common_csv.open()))["cutoff_A"])
        model = pcc.model_path(emp)
        emd_map = fit.REFS / f"emd_{emd}.map"
        res = model_resolution(pdb)
        fsc = score_fsc.map_model_fsc(emd_map, model, W / emp / "mtriage", res)
        lp = W / emp / f"emd_{emd}_{common:.4f}A.mrc"
        if not lp.exists():
            vol = fit.load_volume(emd_map)
            fit.write_volume(lp, fit.lowpass_volume(vol, common).data, vol)
        out = pcc.run(["phenix.map_model_cc", str(model), str(lp), f"resolution={common}",
                       "scattering_table=electron", "ignore_symmetry_conflicts=True",
                       "compute.cc_per_chain=False", "compute.cc_per_residue=False", "compute.fsc=False"],
                      W / emp / "map_model")
        cc = {k: float(p.search(out).group(1)) for k, p in pcc.CC_FIELD_RE.items()}
        rows.append({"dataset": emp, "emd": emd, "pdb": pdb, "model_file": model.name, "model_res_A": res,
                     "ref_fsc_model_0143_A": round(fsc["d_fsc_model_0143"], 2),
                     "ref_fsc_model_05_A": round(fsc["d_fsc_model_05"], 2),
                     "common_res_A": round(common, 4), **{f"ref_{k}": round(v, 4) for k, v in cc.items()}})
        print(rows[-1], flush=True)
    out = S / "reference_pair_scores.csv"
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
