library(ggplot2)
library(dplyr)
library(showtext)
library(paletteer)

# Fonts
font_add_google("Roboto", "roboto")
showtext_auto()

# Colors
colors <- paletteer_d("tvthemes::Aquamarine", n = 2)

# Data
df <- data.frame(
  category = rep(c("1:6", "2:6"), each = 2),
  dataset = rep(c("Template picking", "PartiNet"), times = 2),
  count = c(97460, 211021, 58259, 203014)  # EMPIAR then PartiNet for C1 and C2
)

# Grouped bar chart
ggplot(df, aes(x = category, y = count, fill = dataset)) +
  geom_bar(stat = "identity", position = position_dodge(width = 0.8), width = 0.7) +
  scale_fill_manual(values = c("Template picking" = colors[1], "PartiNet" = colors[2])) +
  scale_y_continuous(labels = scales::comma_format()) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 18),
    axis.text = element_text(size = 18),
    legend.title = element_text(size = 18),
    legend.text = element_text(size = 18),
    plot.title = element_text(size = 16, hjust = 0.5),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title.x = element_text(margin = margin(t = 15)),  # Add top padding to x-axis title
    axis.title.y = element_text(margin = margin(r = 15)),  # Add right padding to y-axis title
  ) +
  labs(x = "Species", y = "Particles", fill = "Method")
