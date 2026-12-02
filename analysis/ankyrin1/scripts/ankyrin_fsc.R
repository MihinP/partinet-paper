library(readr)
library(dplyr)
library(ggplot2)
library(showtext)
library(paletteer)
font_add_google("Roboto", "roboto")
showtext_auto()

# Function to process each file
process_fsc_file <- function(filename, method_name, psize, bsize) {
  df <- read_tsv(filename)
  df_subset <- df %>% 
    select(wave_number, fsc_tightmask)
  df_subset$resolution <- (psize * bsize) / df_subset$wave_number
  df_filtered <- df_subset %>%
    filter(resolution >= 1.5 & resolution <= 8) %>%
    mutate(method = method_name)  # Add method column
  return(df_filtered)
}

# Process all three files
ankyrin_df <- process_fsc_file("data/ankyrin_fsc.txt", "Ankyrin-1 Complex", 0.83, 600)
band3_df <- process_fsc_file("data/band3_fsc.txt", "Band 3", 0.83, 320)

# Combine all dataframes
combined_df <- bind_rows(ankyrin_df, band3_df)

# Create the plot
ggplot(combined_df, aes(x = resolution, y = fsc_tightmask, color = method)) +
  geom_line(size = 1) +
  geom_segment(aes(x = 8, xend = 1.5, y = 0.143, yend = 0.143), 
               linetype = "dashed", color = "black", alpha = 0.7, inherit.aes = FALSE) +
  annotate("text", x = 7.4, y = 0.17, label = "FSC = 0.143", color = "black", size = 5) +
  scale_color_manual(values = c("Ankyrin-1 Complex" = "#f4d49a", "Band 3" = "#f7a1b6")) +
  scale_x_continuous(
    breaks = c(2, 2.5, 3, 3.5, 4, 5, 6, 8),
    labels = c("2", "2.5", "3", "3.5 ", "4", "5", "6", "8"),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    expand = c(0, 0)
  ) +
  coord_trans(x = c("reverse")) +
  labs(x = "Resolution (Å)", 
       y = "Fourier Shell Correlation (Tight Mask)",
       color = "Protein") +
  annotate("text", x = 3.9, y = 0.17, label = "Band 3 3.2 Å", 
           color = "#f7a1b6", size = 5) +  # Bigger
  annotate("text", x = 2.3, y = 0.17, label = "Ankyrin-1 3.1 Å", 
           color = "#f4d49a", size = 5) +  # Bigger
  theme_minimal() +
  theme(
    panel.grid.major = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title = element_text(size = 18),
    axis.line = element_line(color = "black", size = 0.5),
    axis.title.x = element_text(margin = margin(t = 15)),
    axis.title.y = element_text(margin = margin(r = 15)),
    axis.text = element_text(size = 16),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 14),
    legend.position = c(0.95, 0.95),
    legend.justification = c("right", "top"),
    legend.direction = "vertical",
    legend.box.margin = margin(6, 6, 6, 6)
  )