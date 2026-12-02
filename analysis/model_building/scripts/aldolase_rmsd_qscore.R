library(ggplot2)
library(dplyr)
library(tidyr)
library(viridis)
library(showtext)
library(patchwork)
font_add_google("Roboto", "roboto")
showtext_auto()
showtext_opts(dpi = 300)

# Revision 2026: Supplementary Fig 10 (aldolase ModelAngelo confidence / RMSD to 6ALD / Q-score)
# with CryoSegNet and CryoTransformer added and PartiNet replaced by the new run.
#
# Sources
# - PartiNet (J618), CryoSegNet (J594), CryoTransformer (J602):
#     data/new_pipeline/aldolase/aldolase_modelbuilding_per_residue.csv, chain A only
#     (RMSD = ca_dev_A, Q-score = qscore, confidence = ma_confidence)
# - crYOLO, Topaz: the v1 files used for SF10 (unchanged)
#     RMSD       correct_rmsd/aldolase_<picker>_..._chimerax/rmsd_aldolase_<picker>  (one chain, ChimeraX)
#     Q-score    correct_rmsd/aldolase_qscore/aldolase_<picker>_qscore.txt, chain Aa (as in v1 SF10)
#     Confidence ModelAngelo CIF, per-residue mean over all chains (v1 drew all chains on top of
#                each other in one row; the mean gives the same coverage without draw-order effects)
#
# v1 plots: correct_rmsd_script.R (confidence + RMSD) and a Q-score version adapted from
# tcda1_RMSD/tcda1_rmsd.R that was not saved.

pickers <- c("crYOLO", "CryoSegNet", "CryoTransformer", "PartiNet", "Topaz")

# ---- New pickers (per-residue CSV) ----
new <- read.csv("data/new_pipeline/aldolase/aldolase_modelbuilding_per_residue.csv") %>%
  filter(chain == "A") %>%
  transmute(model = picker, residue = resnum,
            confidence = ma_confidence, rmsd = ca_dev_A, qscore = qscore)

# ---- v1 crYOLO and Topaz ----
read_cif_ca <- function(file) {
  lines <- readLines(file)
  atoms <- strsplit(trimws(lines[grepl("^ATOM", lines)]), "\\s+")
  df <- as.data.frame(do.call(rbind, lapply(atoms, `[`, 1:17)), stringsAsFactors = FALSE)
  df %>%
    filter(V4 == "CA") %>%
    transmute(residue = as.numeric(V16), chain = V17, confidence = as.numeric(V15))
}

read_rmsd <- function(file) {
  lines <- readLines(file)
  lines <- lines[grepl(":", lines) & !grepl("header", lines)]
  parts <- strsplit(lines, ":")
  data.frame(residue = as.numeric(trimws(sapply(parts, `[`, 1))),
             rmsd = suppressWarnings(as.numeric(trimws(sapply(parts, `[`, 2)))))
}

v1_picker <- function(picker, qfile) {
  base <- sprintf("data/v1/correct_rmsd/aldolase_%s_v1.0.1_uniprot_sequence", picker)
  conf <- read_cif_ca(sprintf("%s/aldolase_%s_v1.0.1_uniprot_sequence.cif", base, picker)) %>%
    group_by(residue) %>% summarise(confidence = mean(confidence), .groups = "drop")
  rmsd <- read_rmsd(sprintf("%s_chimerax/rmsd_aldolase_%s", base, picker))
  q <- read.csv(qfile) %>% filter(Chain == "Aa") %>% transmute(residue = Number, qscore = Qavg)
  conf %>%
    full_join(rmsd, by = "residue") %>%
    full_join(q, by = "residue") %>%
    mutate(model = picker)
}

old <- bind_rows(
  v1_picker("crYOLO", "data/v1/correct_rmsd/aldolase_qscore/aldolase_cryolo_qscore.txt"),
  v1_picker("Topaz", "data/v1/correct_rmsd/aldolase_qscore/aldolase_topaz_qscore.txt")
)

# ---- Combine on a complete residue grid (unmodelled residues are grey) ----
all_data <- bind_rows(new, old)
res_range <- range(all_data$residue[!is.na(all_data$confidence) | !is.na(all_data$rmsd)])
grid <- expand.grid(residue = seq(res_range[1], res_range[2]), model = pickers,
                    stringsAsFactors = FALSE) %>%
  left_join(all_data, by = c("residue", "model")) %>%
  mutate(model = factor(model, levels = rev(pickers)))  # crYOLO at the top

# ---- Plots (v1 style; aspect ratio scaled from 0.35 for 3 rows to 5 rows) ----
heat_theme <- function(show_x) {
  theme_minimal() +
    theme(panel.grid = element_blank(),
          axis.text.x = if (show_x) element_text(angle = 45, hjust = 1, size = 12) else element_blank(),
          axis.title.x = if (show_x) element_text(size = 14, margin = margin(t = 15)) else element_blank(),
          axis.text.y = element_text(size = 12),
          legend.position = "right",
          aspect.ratio = 0.35 * 5 / 3,
          text = element_text(family = "roboto"),
          plot.margin = margin(10, 10, 0, 10))
}
bar <- guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10, title.position = "left",
                                     title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5)))
x_scale <- scale_x_continuous(expand = c(0, 0), breaks = seq(50, 350, 50))

conf_plot <- ggplot(grid, aes(residue, model, fill = confidence)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "magma", na.value = "gray90", name = "Confidence", limits = c(0, 100)) +
  x_scale + scale_y_discrete(expand = c(0, 0)) + bar + labs(x = NULL, y = NULL) + heat_theme(FALSE)

rmsd_plot <- ggplot(grid, aes(residue, model, fill = rmsd)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "mako", na.value = "gray90", name = "RMSD (Å)",
                       trans = "log10", breaks = c(0.1, 0.25, 1, 4, 10)) +
  x_scale + scale_y_discrete(expand = c(0, 0)) + bar + labs(x = NULL, y = NULL) + heat_theme(FALSE)

q_plot <- ggplot(grid, aes(residue, model, fill = qscore)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "plasma", na.value = "gray90", name = "Q-score", limits = c(0, 1)) +
  x_scale + scale_y_discrete(expand = c(0, 0)) + bar + labs(x = "Residue Number", y = NULL) + heat_theme(TRUE)

p <- conf_plot / rmsd_plot / q_plot

ggsave("outputs/Aldolase_rmsd_qscore.pdf", p, width = 8, height = 9)
ggsave("outputs/Aldolase_rmsd_qscore.png", p, width = 8, height = 9, dpi = 300, bg = "white")

# ---- Summary statistics ----
summary_stats <- grid %>%
  group_by(model) %>%
  summarise(n_modelled = sum(!is.na(confidence)),
            mean_confidence = mean(confidence, na.rm = TRUE),
            n_rmsd = sum(!is.na(rmsd)),
            median_rmsd = median(rmsd, na.rm = TRUE),
            mean_rmsd = mean(rmsd, na.rm = TRUE),
            n_qscore = sum(!is.na(qscore)),
            mean_qscore = mean(qscore, na.rm = TRUE),
            .groups = "drop") %>%
  mutate(across(where(is.double), ~ round(.x, 3)))
print(as.data.frame(summary_stats))
write.csv(summary_stats, "outputs/aldolase_rmsd_qscore_summary.csv", row.names = FALSE)
