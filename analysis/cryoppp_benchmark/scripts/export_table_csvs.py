#!/usr/bin/env python3
"""Table-only CSVs (exactly what the PDF tables show, formatted strings) for download.
  cryoPPP_v2_replicates_table.csv   rows/columns as in cryoPPP_v2_replicates.pdf (datasets as columns)
  supp_mapmodel_alignment_v2_table.csv   the 15 PDF columns of supp_mapmodel_alignment_v2.pdf (105 maps)
  partinet_router_easy_hard_table.csv    copy of the router table data
  modelbuilding_table.csv           key ModelAngelo metrics, aldolase / TcdA1 / MORC2 summaries (no file paths)
Usage: .venv/bin/python -I scripts/export_table_csvs.py <outdir>"""
import csv
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_summary_table_pdf_v2rep as t  # noqa: E402
import make_mapmodel_supp_table as mm  # noqa: E402

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
DL = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/download_20261126")

# 1. cryoPPP v2 replicates
data, ref, rm = t.collect(), t.reference_rows(), t.rmdup_dist()
idx = [t.base.DATASETS.index(ds) for ds in t.DATASETS]
rows = [["Section", "Row"] + t.DATASETS]
for label, vals in t.base.INFO.items():
    rows.append(["", label] + [vals[i].replace("\n", " ").replace("- ", "-") for i in idx])
rows.append(["", "Duplicate removal min. separation (Å)"] + [str(rm[ds]) for ds in t.DATASETS])
for glabel, key, fmt, _ in t.GROUPS:
    if key == "REF":
        for i, lab in enumerate(t.REF_LABELS):
            rows.append(["", lab.replace("\n", " ")] + [f"{ref[ds][i]:.1f}" if ds in ref else "" for ds in t.DATASETS])
        continue
    for p, pname in t.PICKERS:
        rows.append([glabel.replace("\n", " "), pname] + [fmt(data[(ds, p)][key]) for ds in t.DATASETS])
with (OUT / "cryoPPP_v2_replicates_table.csv").open("w", newline="", encoding="utf-8") as fh:
    csv.writer(fh).writerows(rows)

# 2. map-model alignment supp table (PDF columns, PDF formatting)
src = list(csv.DictReader((mm.ROOT / "supp_mapmodel_alignment_v2.csv").open()))
num = {c[2] for c in mm.COLS if c[3] is not str}
hdr = ["Dataset", "EMDB", "PDB"] + [f"{a} {b}".strip() for a, b, *_ in mm.COLS]
with (OUT / "supp_mapmodel_alignment_v2_table.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(hdr)
    for r in src:
        w.writerow([r["dataset"], r["emdb"], r["pdb"].upper()] +
                   [c[3](float(r[c[2]])) if c[2] in num else r[c[2]] for c in mm.COLS])

# 3. router
shutil.copy(DL / "7_router_paths" / "partinet_router_easy_hard.csv", OUT / "partinet_router_easy_hard_table.csv")

# 4. modelbuilding
cols = [("Picker", "picker", None), ("CryoSPARC job", "cs_job", None), ("Hand flipped", "hand_flipped", None),
        ("GS-FSC (Å)", "gsfsc_resolution_A", "{:.2f}"), ("Residues built", "n_residues_built", "{:.0f}"),
        ("Completeness (%)", "completeness_pct", "{:.1f}"),
        ("RMSD pruned (Å)", ("rmsd_tetramer_pruned_A", "rmsd_complex_pruned_A"), "{:.2f}"),
        ("Pairs pruned", ("n_pairs_tetramer_pruned", "n_pairs_complex_pruned"), "{:.0f}"),
        ("RMSD all (Å)", ("rmsd_tetramer_all_A", "rmsd_complex_all_A"), "{:.2f}"),
        ("RMSD all excl. register errors (Å)", "rmsd_complex_all_excl_register_A", "{:.2f}"),
        ("Residues register-flagged", "n_residues_register_flagged", "{:.0f}"),
        ("Mean Cα deviation (Å)", "mean_ca_dev_A", "{:.2f}"), ("Mean Q-score", "mean_qscore", "{:.2f}"),
        ("Mean ModelAngelo confidence", "mean_ma_confidence", "{:.1f}"),
        ("Residues confidence < 90", "n_residues_conf_lt_90", "{:.0f}")]
with (OUT / "modelbuilding_table.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["Dataset", "Reference model"] + [c[0] for c in cols])
    for name, sub, refm in (("Aldolase (EMPIAR-10215)", "aldolase", "6ALD"), ("TcdA1 (EMPIAR-10089)", "tcda1", ""),
                            ("MORC2", "morc2", "")):
        for r in csv.DictReader((DL / "5_modelbuilding_RMSD" / sub / f"{sub}_modelbuilding_summary.csv").open()):
            out = []
            for _, k, f in cols:
                k = next((x for x in (k if isinstance(k, tuple) else (k,)) if x in r), None)
                v = r.get(k, "") if k else ""
                out.append(f.format(float(v)) if (f and v != "") else ("—" if v == "" else v))
            w.writerow([name, refm] + out)
for f in sorted(OUT.glob("*.csv")):
    print(f.name, sum(1 for _ in f.open()) - 1, "rows")
