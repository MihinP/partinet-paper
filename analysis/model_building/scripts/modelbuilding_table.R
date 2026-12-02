# Model-building summary table (aldolase, TcdA1, MORC2 x five pickers), styled like the CryoPPP
# table (Downloads/cryoPPP.pdf). Reads the summary CSVs written by the three *_rmsd_qscore_v2.R
# scripts, writes Modelbuilding_table.html; print it to PDF with Edge/Chrome headless (see bottom).
#
# Definitions (per picker, the chain plotted in the SF8/SF10/SF13 v2 heatmaps):
#   Residues modelled  residues with an RMSD to the reference model (n_rmsd)
#   Coverage (%)       residues modelled / reference sequence length
#   Median RMSD (Å)    median per-residue deviation from the reference model
#   Mean Q-score       mean per-residue Q-score
#   Mean confidence    mean per-residue ModelAngelo confidence
# Best value per dataset is underlined (ties on the displayed value are all underlined).

library(dplyr)

datasets <- data.frame(
  key = c("aldolase", "tcda1", "morc2"),
  empiar = c("10215", "10089", "-"),  # MORC2: in-house dataset
  name = c("Aldolase", "TcdA1", "MORC2"),
  ref = c("6ALD", "4O9Y", "5OF9"),
  seq_len = c(363, 2516, 603),
  summary = c("outputs/aldolase_rmsd_qscore_summary.csv",
              "outputs/tcda1_rmsd_qscore_summary.csv",
              "outputs/morc2_rmsd_qscore_summary.csv")
)
pickers <- c("PartiNet", "crYOLO", "Topaz", "CryoSegNet", "CryoTransformer")

d <- bind_rows(lapply(seq_len(nrow(datasets)), function(i) {
  read.csv(datasets$summary[i]) %>%
    mutate(key = datasets$key[i], coverage = 100 * n_rmsd / datasets$seq_len[i])
}))

fmt <- list(
  n_rmsd          = function(x) formatC(x, format = "d", big.mark = ","),
  coverage        = function(x) sprintf("%.0f", x),
  median_rmsd     = function(x) sprintf("%.2f", x),
  mean_qscore     = function(x) sprintf("%.2f", x),
  mean_confidence = function(x) sprintf("%.1f", x)
)
groups <- list(
  list(var = "n_rmsd",          label = "Residues modelled",  best = max),
  list(var = "coverage",        label = "Coverage (%)",       best = max),
  list(var = "median_rmsd",     label = "Median RMSD (&Aring;)", best = min),
  list(var = "mean_qscore",     label = "Mean Q-score",       best = max),
  list(var = "mean_confidence", label = "Mean confidence",    best = max)
)

cell <- function(var, key, picker) {
  col <- d[d$key == key, ]
  shown <- fmt[[var]](col[[var]])
  num <- as.numeric(gsub(",", "", shown))
  g <- groups[[which(sapply(groups, `[[`, "var") == var)]]
  best <- g$best(num)
  v <- shown[col$model == picker]
  out <- if (as.numeric(gsub(",", "", v)) == best) sprintf("<u>%s</u>", v) else v
  out
}

head_row <- function(label, values, cls = "") {
  sprintf('<tr class="head %s"><td class="grp"></td><th>%s</th>%s</tr>', cls, label,
          paste(sprintf("<td>%s</td>", values), collapse = ""))
}

rows <- c(
  head_row("EMPIAR ID", datasets$empiar, "bold first"),
  head_row("Protein", datasets$name),
  head_row("Reference model (PDB)", datasets$ref),
  head_row("Sequence length", formatC(datasets$seq_len, format = "d", big.mark = ","))
)
for (g in groups) {
  for (j in seq_along(pickers)) {
    p <- pickers[j]
    grp <- if (j == 1) sprintf('<td class="grp" rowspan="%d"><span>%s</span></td>', length(pickers), g$label) else ""
    rows <- c(rows, sprintf('<tr class="%s">%s<th>%s</th>%s</tr>',
                            if (j == length(pickers)) "last" else "", grp, p,
                            paste(sprintf("<td>%s</td>", sapply(datasets$key, function(k) cell(g$var, k, p))),
                                  collapse = "")))
  }
}

# No footnote on the table (removed on request 2026-11-18). Note: the aldolase Topaz Q-score
# rests on 6 residues (v1 chain Aa); see revision_2026/README.md.

html <- paste0('<!doctype html><html><head><meta charset="utf-8"><title>Model-building summary</title><style>
@page { size: 595.44pt 916.38pt; margin: 0; }
body { margin: 0; font-family: Arial, Helvetica, sans-serif; color: #000; background: #fff; }
.page { padding: 40px 38px 26px 38px; }
/* whole-pixel column widths: fractional widths leave hairline gaps in the rules in the PDF */
table { border-collapse: collapse; border-spacing: 0; table-layout: fixed; width: 716px; font-size: 9.5pt; }
td, th { text-align: center; vertical-align: middle; height: 24pt; padding: 0 4px; }
th { font-weight: bold; }
tr.head td, tr.head th { height: 28pt; }
tr.bold td { font-weight: bold; }
td.grp { padding: 0; font-weight: normal; }
/* rules: each cell draws a segment that overlaps its neighbours by 1px so the line is unbroken */
td, th { position: relative; }
tr.head th::after, tr.head td:not(.grp)::after, tr.last td::after, tr.last th::after, td[rowspan]::after {
  content: ""; position: absolute; left: -1px; right: -1px; bottom: 0; border-bottom: 0.75pt solid #000; }
td.grp span { display: inline-block; transform: rotate(-90deg); white-space: nowrap; font-size: 9.5pt; }
u { text-underline-offset: 2pt; text-decoration-thickness: 0.6pt; }
</style></head><body><div class="page"><table>
<colgroup><col style="width:50px"><col style="width:164px"><col style="width:168px"><col style="width:166px"><col style="width:168px"></colgroup>',
  paste(rows, collapse = "\n"), '</table></div></body></html>')
writeLines(html, "outputs/modelbuilding_table.html", useBytes = TRUE)

# PDF (run from Git Bash in this folder):
#   "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless --disable-gpu \
#     --no-pdf-header-footer --print-to-pdf="$(cygpath -w "$PWD")\\outputs\\modelbuilding_table.pdf" \
#     "file:///$(cygpath -m "$PWD")/outputs/modelbuilding_table.html"
