library(readr)
library(dplyr)
library(ggplot2)
library(showtext)
library(paletteer)
font_add_google("Roboto", "roboto")
showtext_auto()
showtext_opts(dpi = 300)

# v2 (revision 2026): adds CryoSegNet and CryoTransformer, and uses the re-processed
# PartiNet run (partinet_FSC_new.txt). Styled to match Fig 3d/h (main_3_tcda1_aldolase.pdf).
# v1 figure script: aldolase_fsc.R

# Parameters
psize = 0.84
bsize = 284

# Function to process each file
process_fsc_file <- function(filename, method_name) {
  df <- read_tsv(filename, show_col_types = FALSE)
  df_subset <- df %>%
    select(wave_number, fsc_tightmask)
  df_subset$resolution <- (psize * bsize) / df_subset$wave_number
  df_subset %>% mutate(method = method_name)
}

# Resolution at FSC = 0.143, linearly interpolated between the bracketing shells
fsc_resolution <- function(df, cutoff = 0.143) {
  i <- which(df$fsc_tightmask < cutoff & seq_len(nrow(df)) > 1)[1]
  w <- df$wave_number[i - 1] + (cutoff - df$fsc_tightmask[i - 1]) *
    (df$wave_number[i] - df$wave_number[i - 1]) /
    (df$fsc_tightmask[i] - df$fsc_tightmask[i - 1])
  (psize * bsize) / w
}

# Process all five files
fsc_list <- list(
  process_fsc_file("data/aldolase/partinet_FSC_new.txt", "PartiNet"),
  process_fsc_file("data/aldolase/CryoTransformer_FSC.txt", "CryoTransformer"),
  process_fsc_file("data/aldolase/CryoSegNet_FSC.txt", "CryoSegNet"),
  process_fsc_file("data/aldolase/crYOLO_FSC.txt", "crYOLO"),
  process_fsc_file("data/aldolase/Topaz_FSC.txt", "Topaz")
)

# Resolution labels, stacked above the FSC = 0.143 line in the empty low-resolution
# region (best resolution on top); five labels crowd the curves at their crossings
label_df <- data.frame(
  method = sapply(fsc_list, function(df) df$method[1]),
  res = sapply(fsc_list, fsc_resolution)
) %>%
  arrange(desc(res)) %>%
  mutate(label = sprintf("%s %.1f Å", method, res),
         resolution = 7.9,
         fsc_tightmask = 0.24 + 0.065 * (row_number() - 1))
# Manual override (requested 2026-11-13): interpolated tight-mask value is 2.45 Å, shown as 2.4 Å
label_df$label[label_df$method == "PartiNet"] <- "PartiNet 2.4 Å"
print(label_df)

combined_df <- bind_rows(fsc_list) %>%
  filter(resolution >= 1.5 & resolution <= 8)

# v1 colours (ltc::trio1) kept for crYOLO, PartiNet and Topaz
trio <- as.character(paletteer_d("ltc::trio1"))
picker_colors <- c(
  crYOLO = trio[1],
  CryoSegNet = "#555555",
  CryoTransformer = "#6FA8DC",
  PartiNet = trio[2],
  Topaz = trio[3]
)

# Create the plot
p <- ggplot(combined_df, aes(x = resolution, y = fsc_tightmask, color = method)) +
  geom_line(linewidth = 1) +
  annotate("segment", x = 8, xend = 1.5, y = 0.143, yend = 0.143,
           linetype = "dashed", color = "black", alpha = 0.7) +
  annotate("text", x = 7.55, y = 0.17, label = "FSC = 0.143", color = "black", size = 5) +  # Bigger
  geom_text(data = label_df, aes(label = label), size = 5, hjust = 0, show.legend = FALSE) +
  scale_color_manual(values = picker_colors) +
  scale_x_reverse(
    breaks = c(2, 2.5, 3, 3.5, 4, 5, 6, 8),
    labels = c("2", "2.5", "3", "3.5 ", "4", "5", "6", "8"),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    limits = c(min(combined_df$fsc_tightmask, -0.05) - 0.02, 1),
    breaks = seq(0, 1, 0.25),
    expand = c(0, 0)
  ) +
  labs(x = "Resolution (Å)",
       y = "Fourier Shell Correlation (Tight Mask)",
       color = "Particle Picker") +
  theme_minimal() +
  theme(
    panel.grid.major = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title = element_text(size = 18),  # Bigger axis titles
    axis.line.x = element_line(color = "black", linewidth = 0.5),
    axis.title.x = element_text(margin = margin(t = 15)),  # Add top padding to x-axis title
    axis.title.y = element_text(margin = margin(r = 15)),  # Add right padding to y-axis title
    axis.text = element_text(size = 16),   # Bigger axis labels/tick labels
    legend.title = element_text(size = 16),  # Bigger legend title
    legend.text = element_text(size = 14),   # Bigger legend text
    legend.position = c(0.95, 0.95),
    legend.justification = c("right", "top"),
    legend.direction = "vertical",
    legend.box.margin = margin(6, 6, 6, 6)
  )

# Same page size as the v1 panels placed in Fig 3 (701 x 464 pt)
ggsave("outputs/aldolase_fsc.pdf", p, width = 701 / 72, height = 464 / 72)
ggsave("outputs/aldolase_fsc.png", p, width = 701 / 72, height = 464 / 72, dpi = 300, bg = "white")
