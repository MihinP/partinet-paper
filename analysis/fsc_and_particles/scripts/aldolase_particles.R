library(ggplot2)
library(dplyr)
library(paletteer)
library(showtext)
library(ggsci)

font_add_google("Roboto", "roboto")
showtext_auto()
showtext_opts(dpi = 300)

# Revision 2026: adds CryoSegNet and CryoTransformer. v1 figure script: aldolase_particles.R
# crYOLO and Topaz counts are the v1 values. PartiNet counts are from the new run used in
# the revised FSC plot (aldolase/partinet_FSC_new.txt); v1 run was 364,185 -> 212,176.

pickers <- c("crYOLO", "CryoSegNet", "CryoTransformer", "PartiNet", "Topaz")

# Create the data
particle_data <- data.frame(
  method = rep(c("PartiNet", "crYOLO", "Topaz", "CryoSegNet", "CryoTransformer"), each = 2),
  stage = rep(c("Picked", "Refinement"), 5),
  count = c(1013146, 342752,  # PartiNet (new run, matches aldolase/partinet_FSC_new.txt)
            1621138, 57639,   # crYOLO
            61822, 23078,     # Topaz
            386472, 30907,    # CryoSegNet
            449162, 87907)    # CryoTransformer
) %>%
  mutate(method = factor(method, levels = pickers))

p <- ggplot(particle_data, aes(x = method, y = count, fill = stage)) +
  geom_col(position = "dodge", width = 0.7, alpha = 1) +
  scale_fill_paletteer_d("PrettyCols::Beach") +
  labs(
    x = "Particle Picker",
    y = "Number of Particles",
    fill = "Stage"
  ) +
  scale_y_continuous(labels = scales::comma_format()) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 14),
    axis.text = element_text(size = 12),
    legend.title = element_text(size = 12),
    legend.text = element_text(size = 11),
    plot.title = element_text(size = 16, hjust = 0.5),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title.x = element_text(margin = margin(t = 15)),
    axis.title.y = element_text(margin = margin(r = 15))
  )

# Same page size as the v1 panel placed in Fig 3 (701 x 464 pt)
ggsave("outputs/aldolase_particles.pdf", p, width = 701 / 72, height = 464 / 72)
ggsave("outputs/aldolase_particles.png", p, width = 701 / 72, height = 464 / 72, dpi = 300, bg = "white")
