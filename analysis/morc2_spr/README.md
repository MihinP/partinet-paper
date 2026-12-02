# MORC2–H3K9me3 surface plasmon resonance (SF18)

Surface plasmon resonance analysis of MORC2 binding to an H3K9me3 peptide.

| Path | Contents |
|---|---|
| `data/winnies_data.csv` | SPR sensorgrams read by the script: time (s) and response at 0–500 nM peptide |
| `data/winnies_data.xlsx` | Spreadsheet the CSV was exported from |
| `scripts/morc2_spr.R` | SPR plot |

```sh
cd analysis/morc2_spr
Rscript scripts/morc2_spr.R
```

The script is unchanged from the first version and draws to the active graphics device; run it in RStudio, or wrap it in `pdf(...)`/`dev.off()`.
