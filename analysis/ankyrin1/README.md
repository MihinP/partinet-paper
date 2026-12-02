# Ankyrin-1 and Band 3, EMPIAR-11043 (Fig 5)

| Script | Panel | Input |
|---|---|---|
| `scripts/ankyrin_fsc.R` | FSC curves for Ankyrin-1 and Band 3 | `data/ankyrin_fsc.txt`, `data/band3_fsc.txt` |
| `scripts/ankyrin_box_confidence.R` | Fig 5c, box size against confidence for PartiNet picks | `data/yolo_box_data_box.csv` (not included) |

```sh
cd analysis/ankyrin1
Rscript scripts/ankyrin_fsc.R
```

**Fig 5c input is not in this repository.** `yolo_box_data_box.csv` has one row per PartiNet pick on EMPIAR-11043 and is 2.1 GB, above GitHub's file-size limit. Place it in `data/` to run `ankyrin_box_confidence.R`.

The scripts are unchanged from the first version and draw to the active graphics device; run them in RStudio, or wrap them in `pdf(...)`/`dev.off()`.
