# FSC curves and particle counts (Fig 3, Fig 4)

FSC curves (tight mask) for the final reconstructions from each picker's particles, and the number of particles picked and used in the final refinement.

| Script | Panel | Output |
|---|---|---|
| `scripts/tcda1_fsc.R` | Fig 3, TcdA1 FSC | `outputs/tcda1_fsc.pdf/.png` |
| `scripts/tcda1_particles.R` | Fig 3, TcdA1 particle counts | `outputs/tcda1_particles.pdf/.png` |
| `scripts/aldolase_fsc.R` | Fig 3, aldolase FSC | `outputs/aldolase_fsc.pdf/.png` |
| `scripts/aldolase_particles.R` | Fig 3, aldolase particle counts | `outputs/aldolase_particles.pdf/.png` |
| `scripts/morc2_fsc.R` | Fig 4c, MORC2 FSC | `outputs/morc2_fsc.pdf/.png` |

```sh
cd analysis/fsc_and_particles
Rscript scripts/tcda1_fsc.R
```

## Data

`data/<protein>/` holds the CryoSPARC FSC exports (tab-separated; the scripts use `wave_number` and `fsc_tightmask`). Resolution is computed as pixel size × box size / wave number:

| Protein | Pixel size (Å) | Box (px) |
|---|---|---|
| Aldolase | 0.84 | 284 |
| TcdA1 | 1.14 | 384 |
| MORC2 | 0.82 | 256 |

The aldolase PartiNet curve is from the re-processed run (`partinet_FSC_new.txt`). TcdA1 and MORC2 CryoSegNet and CryoTransformer use the updated exports (`*_updated.txt`).

Particle counts are typed into the particle scripts: picked, and in the final refinement. The aldolase PartiNet counts are from the re-processed run.

## Labels

The resolution labels on the FSC plots are set in each script:
- **TcdA1 and MORC2:** all labels set by hand.
- **Aldolase:** interpolated from the curves at FSC = 0.143, except PartiNet, which is set by hand to 2.4 Å.

Each script prints the interpolated tight-mask values next to the labels for comparison. On MORC2, cryoSPARC's corrected (noise-substituted) FSC gives PartiNet 2.28, crYOLO 2.49, CryoSegNet 2.55, CryoTransformer 2.59 and Topaz 2.75 Å.
