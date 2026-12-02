# Picking speed (Fig 3a, 4a, 5a, 6a)

PartiNet and crYOLO picking time on each dataset, plotted as micrographs per second with the fold speed-up.

| Path | Contents |
|---|---|
| `data/picking_speed.csv` | Dataset, picker, number of micrographs, picking time (s) |
| `scripts/picking_speed.R` | One bar chart per dataset (10089 and 10215 for Fig 3a, MORC2 for Fig 4a, 11043 for Fig 5a, 12531 for Fig 6a), then one with all datasets |

```sh
cd analysis/picking_speed
Rscript scripts/picking_speed.R
```

The script is unchanged from the first version and draws to the active graphics device; run it in RStudio, or wrap it in `pdf(...)`/`dev.off()` to save the plots.
