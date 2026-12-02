# MlaCD, EMPIAR-12531 (Fig 6)

| Script | Panel | Input |
|---|---|---|
| `scripts/mlac_particles.R` | Fig 6b, particles in the final reconstructions: published workflow against PartiNet (counts are in the script) | none |
| `scripts/mlac_fsc.R` | Fig 6c, FSC curves for the 1:6 and 2:6 stoichiometry species | `data/c1_fsc.txt`, `data/c2_fsc.txt` |
| `scripts/mlac_euler.R` | Viewing-direction heatmap | `data/C2_orientations.csv` (`C1_orientations.csv` is the other species) |

```sh
cd analysis/mlacd
Rscript scripts/mlac_fsc.R
```

The scripts are unchanged from the first version and draw to the active graphics device; run them in RStudio, or wrap them in `pdf(...)`/`dev.off()`.
