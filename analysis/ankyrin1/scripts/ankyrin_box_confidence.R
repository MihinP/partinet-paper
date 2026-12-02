library(readr)
library(ggplot2)
library(paletteer)
library(ggExtra)
library(cowplot)
library(tidyverse)
library(dplyr)
library(ggdensity)
library(ggtext)
library(showtext)

font_add_google("Roboto", "roboto")
font_add_google("Roboto Condensed", "roboto-condensed")
showtext_auto()

data <- read_csv("data/yolo_box_data_box.csv", 
                 progress = show_progress(),
                 col_names = TRUE)

data_filtered <- data %>%
  filter(confidence > 0.1, area > 300, area < 750) %>%
  mutate(
    region = case_when(
      area < 500 ~ "Band 3",
      area >= 500 ~ "Ankyrin-1 complex",
      TRUE ~ "other"
    )
  )

# Compute density peaks (mode and peak height) by region
region_peaks <- data_filtered %>%
  group_by(region) %>%
  summarise(
    dens = list(density(area, na.rm = TRUE))
  ) %>%
  rowwise() %>%
  mutate(
    mode_area = dens$x[which.max(dens$y)],
    peak_height = dens$y[which.max(dens$y)]
  ) %>%
  select(region, mode_area, peak_height) %>%
  ungroup()

head(data_filtered)

# Extract colors as character vector
col_vector <- as.character(paletteer_d("trekcolors::andorian"))

# Create a continuous color ramp function
colour_c <- colorRampPalette(col_vector)
margin_colour <- c("#FED789FF", "#F26386FF")

h_main <- ggplot(data_filtered, aes(x = confidence, y = area), alpha = 0.6) +
  stat_bin_hex(bins = 93) +
  theme_minimal(base_size = 12,base_family = 'roboto') +
  scale_fill_gradientn(colours = colour_c(200), 
                       trans = "log10",
                       breaks = c(0.1, 1, 10, 100),  # Custom legend breaks
                       labels = c("0.1", "1", "10", "100"),  # Custom labels (optional)
                       labs(fill = "Number of particles")) +
  scale_x_log10(labels =scales::label_number(scale = 100, suffix = "", accuracy = 1),
                limits = c(0.1, 1)) +  # Set x limits here
  scale_y_continuous(limits = c(300, 750)) +
  labs(x = "Confidence (%)", y = "Box Size (pix)") +
  annotation_logticks(sides = "b") +
  coord_cartesian(xlim = c(min(data_filtered$confidence), max(data_filtered$confidence)),
                  ylim = c(min(data_filtered$area), max(data_filtered$area))) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,
                                title.position = "left",      # Put title on the left side
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5)  # Rotate 90 degrees
                                )) +
  theme(
    legend.position = c(0.95, 0.175),
    legend.justification = c(1, 0),
    legend.background = element_rect(fill = "white", 
                                     colour = paletteer_d("trekcolors::andorian")[5]),
  ) +
  geom_hdr_lines(aes(x = confidence, y = area, colour = region), 
                 show.legend = FALSE, linewidth = 2, linetype = "dashed") +
  scale_colour_manual(values = margin_colour)

h_right <- ggplot() +
  geom_density(data = data_filtered, aes(x = area, fill = region, colour = region), 
               alpha = 0.6) +
  theme_void(base_size = 12,base_family = 'roboto') +
  scale_colour_manual(values = margin_colour) +
  scale_fill_manual(values = margin_colour) +
  theme(
    legend.position = c(0.6, 0.9),
    legend.background = element_rect(fill = "white", 
                                     colour = "white")
  ) +
  labs(fill = NULL, colour = NULL) +
  geom_segment(
    data = region_peaks,
    aes(x = mode_area, xend = mode_area, y = 0, yend = peak_height, colour = region),
    linewidth = 1, show.legend = FALSE
  ) +
  geom_label(
    data = region_peaks,
    aes(x = mode_area, y = peak_height/2, label = round(mode_area, 0), colour = region),
    fill = "white",           # White background
    colour = alpha("transparent", 0),  # Transparent text
    label.size = 10,
    label.r = unit(0.15, "lines"), 
    label.padding = unit(0.15, "lines"),
    show.legend = FALSE
  ) +
  # Second layer: black text only
  geom_text(
    data = region_peaks,
    aes(x = mode_area, y = peak_height/2, label = round(mode_area, 0)),
    colour = "black",         # Black text
    size = 3,
    show.legend = FALSE
  ) +
  coord_flip() +
  theme(plot.margin = margin(0, 0, 0, 0))


# Combine plots (only main plot and right marginal)
h_combined <- plot_grid(
  h_main, h_right,
  ncol = 2, nrow = 1,
  rel_widths = c(3, 1),
  align = "h"
)

h_combined

