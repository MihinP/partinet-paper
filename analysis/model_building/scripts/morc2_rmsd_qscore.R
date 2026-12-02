library(ggplot2)
library(dplyr)
library(tidyr)
library(viridis)
library(showtext)
library(patchwork)
font_add_google("Roboto", "roboto")
showtext_auto()
showtext_opts(dpi = 300)

# Revision 2026: Supplementary Fig 13 (MORC2 ModelAngelo confidence / RMSD to 5OF9 / Q-score)
# with CryoSegNet and CryoTransformer added.
#
# Sources
# - CryoSegNet (J283), CryoTransformer (J320):
#     data/new_pipeline/morc2/morc2_modelbuilding_per_residue.csv, most complete chain per picker
#     (RMSD = ca_dev_A, Q-score = qscore, confidence = ma_confidence)
# - PartiNet, crYOLO, Topaz: the v1 files in modelangelo/ (unchanged; as in modelangelo/modelangelo.R)
#     RMSD       ChimeraX per-residue backbone RMSD (<picker>_rmsd)
#     Q-score    <picker>_qscore.txt, same chain as v1 (PartiNet Aa, Topaz Ab, crYOLO A)
#     Confidence <picker>_confidence.cif, per-residue mean over all chains (v1 drew all chains on top
#                of each other in one row; the mean gives the same coverage without draw-order effects)
#
# v1 figure script: modelangelo/modelangelo.R

pickers <- c("crYOLO", "CryoSegNet", "CryoTransformer", "PartiNet", "Topaz")

# ---- New pickers (per-residue CSV) ----
csv <- read.csv("data/new_pipeline/morc2/morc2_modelbuilding_per_residue.csv")
best_chain <- csv %>% count(picker, chain) %>% group_by(picker) %>% slice_max(n, n = 1, with_ties = FALSE)
print(as.data.frame(best_chain))
new <- csv %>%
  semi_join(best_chain, by = c("picker", "chain")) %>%
  transmute(model = picker, residue = resnum,
            confidence = ma_confidence, rmsd = ca_dev_A, qscore = qscore)

# ---- v1 PartiNet, crYOLO and Topaz ----
read_cif_ca <- function(file) {
  lines <- readLines(file)
  atoms <- strsplit(trimws(lines[grepl("^ATOM", lines)]), "\\s+")
  df <- as.data.frame(do.call(rbind, lapply(atoms, `[`, 1:17)), stringsAsFactors = FALSE)
  df %>%
    filter(V4 == "CA") %>%
    transmute(residue = as.numeric(V16), chain = V17, confidence = as.numeric(V15))
}

read_rmsd <- function(file) {
  lines <- readLines(file, warn = FALSE)
  lines <- lines[grepl(":", lines) & !grepl("header", lines)]
  parts <- strsplit(lines, ":")
  data.frame(residue = as.numeric(trimws(sapply(parts, `[`, 1))),
             rmsd = suppressWarnings(as.numeric(trimws(sapply(parts, `[`, 2)))))
}

read_qscore <- function(file, chain_id) {
  lines <- readLines(file)
  lines <- lines[!grepl("^-", lines)]
  df <- read.table(text = lines, header = TRUE, stringsAsFactors = FALSE)
  df %>% filter(Chain == chain_id) %>% transmute(residue = Number, qscore = Qavg)
}

v1_picker <- function(picker, prefix, q_chain) {
  conf <- read_cif_ca(sprintf("data/v1/modelangelo/%s_confidence.cif", prefix)) %>%
    group_by(residue) %>% summarise(confidence = mean(confidence), .groups = "drop")
  rmsd <- read_rmsd(sprintf("data/v1/modelangelo/%s_rmsd", prefix))
  q <- read_qscore(sprintf("data/v1/modelangelo/%s_qscore.txt", prefix), q_chain)
  conf %>%
    full_join(rmsd, by = "residue") %>%
    full_join(q, by = "residue") %>%
    mutate(model = picker)
}

old <- bind_rows(
  v1_picker("PartiNet", "partinet", "Aa"),
  v1_picker("Topaz", "topaz", "Ab"),
  v1_picker("crYOLO", "cryolo", "A")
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
x_scale <- scale_x_continuous(expand = c(0, 0), breaks = seq(50, 550, 50))

conf_plot <- ggplot(grid, aes(residue, model, fill = confidence)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "magma", na.value = "gray90", name = "Confidence", limits = c(0, 100)) +
  x_scale + scale_y_discrete(expand = c(0, 0)) + bar + labs(x = NULL, y = NULL) + heat_theme(FALSE)

rmsd_plot <- ggplot(grid, aes(residue, model, fill = rmsd)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "mako", na.value = "gray90", name = "RMSD (Å)",
                       trans = "log10", breaks = c(0.25, 1, 4, 16)) +
  x_scale + scale_y_discrete(expand = c(0, 0)) + bar + labs(x = NULL, y = NULL) + heat_theme(FALSE)

q_plot <- ggplot(grid, aes(residue, model, fill = qscore)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "plasma", na.value = "gray90", name = "Q-score", limits = c(0, 1)) +
  x_scale + scale_y_discrete(expand = c(0, 0)) + bar + labs(x = "Residue Number", y = NULL) + heat_theme(TRUE)

p <- conf_plot / rmsd_plot / q_plot

ggsave("outputs/MORC2_rmsd_qscore.pdf", p, width = 8, height = 9)
ggsave("outputs/MORC2_rmsd_qscore.png", p, width = 8, height = 9, dpi = 300, bg = "white")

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
write.csv(summary_stats, "outputs/morc2_rmsd_qscore_summary.csv", row.names = FALSE)
