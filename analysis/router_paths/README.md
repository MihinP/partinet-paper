# Router easy/hard paths (SF7)

How many micrographs PartiNet's adaptive router sent to the easy path (Detector 1) and the hard path (Detector 2) on each dataset. Counts come from the `Router paths:` line in each PartiNet detect log. Every run used denoised PNGs, the `denoised_micrographs_v2.pt` weights and a router threshold (dy) of 0.5.

| Dataset | Easy | Hard | Hard (%) |
|---|---|---|---|
| EMPIAR-10017 | 84 | 0 | 0.0 |
| EMPIAR-10081 | 300 | 0 | 0.0 |
| EMPIAR-10093 | 300 | 0 | 0.0 |
| EMPIAR-10345 | 300 | 0 | 0.0 |
| EMPIAR-10389 | 300 | 0 | 0.0 |
| EMPIAR-10532 | 300 | 0 | 0.0 |
| EMPIAR-11056 | 13 | 292 | 95.7 |
| Aldolase (EMPIAR-10215) | 537 | 484 | 47.4 |
| TcdA1 (EMPIAR-10089) | 74 | 23 | 23.7 |
| MORC2 | 6,142 | 6 | 0.1 |

| Path | Contents |
|---|---|
| `data/partinet_router_easy_hard.csv` | The counts above, with totals and percentages |
| `outputs/partinet_router_easy_hard.pdf` | SF7, a table in the style of Table 1 |
| `scripts/make_router_table_pdf.py` | Draws the PDF with `reportlab` |
| `scripts/make_summary_table_pdf.py` | Fonts and layout shared with Table 1 (copied from `../cryoppp_benchmark/scripts/`) |

```sh
cd analysis/router_paths
python scripts/make_router_table_pdf.py   # reads data/, writes outputs/partinet_router_easy_hard.pdf
```

The script's input and output paths were changed from the HPC layout to `data/` and `outputs/`. It needs `reportlab` and the Liberation Sans fonts at `/usr/share/fonts/liberation-sans/` (a Linux path, set in `make_summary_table_pdf.py`).

## Notes

- EMPIAR-10389 adds up halves A (164) and B (136).
- The MORC2 row comes from the earlier project's router-threshold sweep (`partinet_dy_sweep/results.txt`) at dy 0.5.
