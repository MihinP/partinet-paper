library(readr)
library(dplyr)
library(ggplot2)
library(showtext)
library(paletteer)
font_add_google("Roboto", "roboto")
showtext_auto()

# Parameters
psize = 0.75
bsize = 350

# Function to process each file
process_fsc_file <- function(filename, method_name) {
  df <- read_tsv(filename)
  df_subset <- df %>% 
    select(wave_number, fsc_tightmask)
  df_subset$resolution <- (psize * bsize) / df_subset$wave_number
  df_filtered <- df_subset %>%
    filter(resolution >= 2 & resolution <= 8) %>%
    mutate(method = method_name)  # Add method column
  return(df_filtered)
}

# Process all three files
c1_df <- process_fsc_file("data/c1_fsc.txt", "MlaCD 1:6 ")
c2_df <- process_fsc_file("data/c2_fsc.txt", "MlaCD 2:6")


# Combine all dataframes
combined_df <- bind_rows(c1_df, c2_df)
knicks_colors <- paletteer_d("tvthemes::Aquamarine", n = 2)

# Create the plot
ggplot(combined_df, aes(x = resolution, y = fsc_tightmask, color = method)) +
  geom_line(size = 1) +
  geom_segment(aes(x = 8, xend = 2, y = 0.143, yend = 0.143), 
               linetype = "dashed", color = "black", alpha = 0.7, inherit.aes = FALSE) +
  annotate("text", x = 7.55, y = 0.17, label = "FSC = 0.143", color = "black", size = 5) +  # Bigger
  scale_color_paletteer_d("tvthemes::Aquamarine") +
  scale_x_continuous(
    breaks = c(0,1,2,2.5, 3, 3.5, 4, 5, 6, 8),
    labels = c("0", "1", "2", "2.5", "3", "3.5 ", "4", "5", "6", "8"),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    expand = c(0, 0)
  ) +
  annotate("text", x = 4.25, y = 0.17, label = "3.7 Å", 
           color = knicks_colors[1], size = 10) +  # Bigger
  annotate("text", x = 2.75, y = 0.17, label = "3.4 Å", 
           color = knicks_colors[2], size = 10) +  # Bigger
  coord_trans(x = c("reverse")) +
  labs(x = "Resolution (Å)", 
       y = "Fourier Shell Correlation (Tight Mask)",
       color = "Species") +
  theme_minimal() +
  theme(
    panel.grid.major = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title = element_text(size = 18),  # Bigger axis titles
    axis.line = element_line(color = "black", size = 0.5),
    axis.title.x = element_text(margin = margin(t = 25)),  # Add top padding to x-axis title
    axis.title.y = element_text(margin = margin(r = 25)),  # Add right padding to y-axis title
    axis.text = element_text(size = 16),   # Bigger axis labels/tick labels
    legend.title = element_text(size = 16),  # Bigger legend title
    legend.text = element_text(size = 16),   # Bigger legend text
    legend.position = c(0.85, 0.95),
    legend.justification = c("right", "top"),
    legend.direction = "vertical",
    legend.box.margin = margin(6, 6, 6, 6)
  )


