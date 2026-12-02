# Workflow figures (SF14, SF16, SF19)

Scripts that rebuilt the TcdA1, aldolase and MORC2 processing-workflow figures with five picker columns. The PartiNet, Topaz and crYOLO map images are cropped from the first-version figures. The CryoTransformer and CryoSegNet maps are rendered in ChimeraX in the same pose.

| Path | Contents |
|---|---|
| `scripts/crop_original.py`, `scripts/pdf_text.py` | Crop the map images and read the text positions from the first-version workflow PDFs |
| `scripts/orient_search.py`, `scripts/render_pose.py` | ChimeraX: find the view that matches each first-version image, and render a map in that view |
| `scripts/render_all.py`, `scripts/render_config.json` | ChimeraX: fit the CryoTransformer and CryoSegNet maps to the reference and render them (map paths are in the config) |
| `scripts/build_figure.py`, `scripts/sheet.py` | Assemble the five-column figure |
| `outputs/supp_7_tcdA1-workflow.*` | TcdA1 workflow (SF14) |
| `outputs/supp_9_aldolase-workflow.*` | Aldolase workflow (SF16) |
| `outputs/supp_12_morc2-workflow.*` | MORC2 workflow (SF19) |

The scripts ran on the WEHI HPC with ChimeraX (`chimerax --nogui --offscreen --script ...`) and read CryoSPARC maps by absolute path, so they don't run elsewhere without changes.

## Outputs and the submitted figures

The figures in `outputs/` are the scripts' latest output (HPC snapshots of 1 and 2 December 2026), and they are the SI figures (`figures/supplementary/sf14_…`, `sf16_…`, `sf19_…`). They replace the 23 November versions in the revision's figure folder. In these versions, CryoTransformer and CryoSegNet stop after homogeneous refinement, and a footnote says they weren't taken through Non-Uniform Refinement or Reference Based Motion Correction.
