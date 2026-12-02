library(readr)
library(dplyr)
library(ggplot2)
library(showtext)
library(paletteer)
library(tidyverse)
library("ggsci")


font_add_google("Roboto", "roboto")
showtext_auto()

raw_data <- read_file_raw("data/winnies_data.csv")
decoded_data <- iconv(rawToChar(raw_data), from = "latin1", to = "UTF-8")
data <- read_csv(I(decoded_data), col_names = TRUE)

head(data)
colnames(data)

# Clean column names again if needed
colnames(data) <- trimws(colnames(data))

# Pivot to long format
data_long <- data %>%
  pivot_longer(
    cols = -`Time (sec)`,
    names_to = "Concentration",
    values_to = "Response"
  )

# Remove 'nM' and convert concentrations to numeric for sorting
data_long <- data_long %>%
  filter(`Time (sec)` > 1.3) %>%
  mutate(
    Concentration = str_trim(Concentration),
    Conc_numeric = as.numeric(str_remove(Concentration, " nM")),
    Concentration = factor(Concentration, levels = unique(Concentration[order(Conc_numeric)]))
  )

# Plot
ggplot(data_long, aes(x = `Time (sec)`, y = Response, color = Concentration)) +
  geom_line(size = 1.5) +
  labs(
    x = "Time (sec)",
    y = "Response (RU)",
    color = "Concentration"
  ) +
  theme_minimal() +
  guides(color = guide_legend(reverse = TRUE)) +
  scale_color_paletteer_d("MoMAColors::Ernst") +
  theme(
    axis.title = element_text(size = 18),  # Bigger axis titles
    axis.title.x = element_text(margin = margin(t = 15)),  # Add top padding to x-axis title
    axis.title.y = element_text(margin = margin(r = 15)),  # Add right padding to y-axis title
    axis.text = element_text(size = 16),   # Bigger axis labels/tick labels
    legend.title = element_text(size = 16),  # Bigger legend title
    legend.text = element_text(size = 14),   # Bigger legend text
  )
