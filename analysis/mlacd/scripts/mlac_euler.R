library(ggplot2)
library(scales)
library(dplyr)
library(viridis)
library(showtext)
library(paletteer)
font_add_google("Roboto", "roboto")
showtext_auto()


# Load data
df <- read.csv("data/C2_orientations.csv")

df2 <- df %>%
  filter(azimuth >= -pi & azimuth <= pi,
         elevation >= -pi/2 & elevation <= pi/2)

p <- ggplot(df2, aes(x = azimuth, y = elevation)) +
  stat_bin_hex(bins = 37) +
  scale_fill_viridis(
    name = "Particles",
    trans = "log10",
    breaks = c(1, 10, 100, 1000),
    labels = c("1", "10", "100", "1000"),
    guide = guide_colorbar(
      barheight = unit(10, "cm"),   # Adjust height here
      barwidth = unit(1, "cm"),     # Optional: adjust width
      ticks.colour = "white",
      ticks.linewidth = 1
    )
  ) +
  scale_x_continuous(
    breaks = c(-pi, -pi/2, 0, pi/2, pi),
    labels = c("-π", "-π/2", "0", "π/2", "π")
  ) +
  scale_y_continuous(
    breaks = c(-pi/2, -pi/4, 0, pi/4, pi/2),
    labels = c("-π/2", "-π/4", "0", "π/4", "π/2")
  ) +
  labs(x = "Azimuth", y = "Elevation") +
  theme_minimal() +
  theme(
    panel.grid.major = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title = element_text(size = 18),
    axis.text = element_text(size = 16),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 16),
    legend.direction = "vertical",
    legend.box.margin = margin(6, 6, 6, 6),
    axis.line = element_blank()
  )

print(p)


print(p)
