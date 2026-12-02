library(readr)
library(dplyr)
library(ggplot2)
library(showtext)
library(paletteer)
font_add_google("Roboto", "roboto")
showtext_auto()
showtext_opts(dpi = 300)

# Revision 2026: adds CryoSegNet and CryoTransformer to the Fig 4 MORC2 FSC.
# Styled like Aldolase/TcdA1_FSC_v2. v1 figure script: morc2_fsc_v2.R

# Parameters
psize = 0.82
bsize = 256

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
  process_fsc_file("data/morc2/partinet_fsc.txt", "PartiNet"),
  # Updated exports (2026-11-16); the 13 Nov files (cryo*_fsc.txt) are superseded
  process_fsc_file("data/morc2/cryotransformer_fsc_updated.txt", "CryoTransformer"),
  process_fsc_file("data/morc2/cryosegnet_fsc_updated.txt", "CryoSegNet"),
  process_fsc_file("data/morc2/cryolo_fsc.txt", "crYOLO"),
  process_fsc_file("data/morc2/topaz_fsc.txt", "Topaz")
)

# Resolution labels, stacked above the FSC = 0.143 line in the empty low-resolution
# region; five labels crowd the curves at their crossings.
# Label values are set by hand (requested 2026-11-16), listed top to bottom. PartiNet, crYOLO and
# Topaz keep the tight-mask values shown before; cryoSPARC's corrected FSC gives 2.3 / 2.5 / 2.7 Å
# (the v1 Fig 4 labels). The interpolated tight-mask values are printed below for reference.
label_values <- c(PartiNet = 2.3, crYOLO = 2.5, CryoSegNet = 2.6, CryoTransformer = 2.6, Topaz = 2.8)
label_df <- data.frame(
  method = sapply(fsc_list, function(df) df$method[1]),
  res = sapply(fsc_list, fsc_resolution)
) %>%
  mutate(order = match(method, names(label_values))) %>%
  arrange(desc(order)) %>%
  mutate(label = sprintf("%s %.1f Å", method, label_values[method]),
         resolution = 5.9,
         fsc_tightmask = 0.24 + 0.065 * (row_number() - 1))
print(label_df)

combined_df <- bind_rows(fsc_list) %>%
  filter(resolution >= 1.5 & resolution <= 6)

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
  annotate("segment", x = 6, xend = 1.5, y = 0.143, yend = 0.143,
           linetype = "dashed", color = "black", alpha = 0.7) +
  annotate("text", x = 5.6, y = 0.17, label = "FSC = 0.143", color = "black", size = 5) +  # Bigger
  geom_text(data = label_df, aes(label = label), size = 5, hjust = 0, show.legend = FALSE) +
  scale_color_manual(values = picker_colors) +
  scale_x_reverse(
    breaks = c(2, 2.5, 3, 3.5, 4, 5, 6),
    labels = c("2", "2.5", "3", "3.5 ", "4", "5", "6"),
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

# Same page size as the v1 panel placed in Fig 4 (657 x 463 pt)
ggsave("outputs/morc2_fsc.pdf", p, width = 657 / 72, height = 463 / 72)
ggsave("outputs/morc2_fsc.png", p, width = 657 / 72, height = 463 / 72, dpi = 300, bg = "white")
