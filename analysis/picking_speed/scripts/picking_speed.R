library(ggplot2)
library(dplyr)
library(paletteer)
library(showtext)
library(ggsci)
library(tidyverse)

comp_data <- read_csv("data/picking_speed.csv") 

df <- comp_data %>%
    filter(dataset %in% c("10089", "10215"))
head(df)

df <- df %>% mutate(pics_per_sec = no_micrographs / seconds)

# Make dataset a factor so it's categorical
df <- df %>% 
  mutate(dataset = factor(dataset))

# Calculate speedup: PartiNet speed / crYOLO speed
speedup_df <- df %>%
  select(dataset, picker, pics_per_sec) %>%
  pivot_wider(names_from = picker, values_from = pics_per_sec) %>%  # wide format
  mutate(speedup = PartiNet / crYOLO)

# Add explicit position for cryOLO bars (since dodge moves them)
# We know there are 2 bars per group, width=0.7, so each bar is offset by 0.35
speedup_df <- speedup_df %>%
  mutate(
    dataset_num = as.numeric(dataset),
    cryo_x = dataset_num - 0.35/2,  # approx left bar position
    partinet_x = dataset_num - 0.35/2,
    label = paste0(round(speedup, 0), "× faster")
  )

ggplot(df, aes(x = dataset, y = pics_per_sec, fill = picker)) +
  geom_col(position = position_dodge2(padding = 0.0), width = 0.7, alpha = 0.8) +
  scale_fill_paletteer_d("nbapalettes::bulls") +
  
  # Vertical dashed line between tops
  geom_segment(data = speedup_df,
               aes(x = cryo_x, xend = partinet_x,
                   y = crYOLO, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  # Label directly above cryOLO bar
  geom_text(data = speedup_df,
            aes(x = cryo_x-0.2, y = crYOLO + 0.05 * max(PartiNet), label = label),
            inherit.aes = FALSE, vjust = -0.5, size = 4) +
  
  # Horizontal dash at top of vertical line
  geom_segment(data = speedup_df,
               aes(x = (cryo_x + partinet_x)/2 - 0.1,
                   xend = (cryo_x + partinet_x)/2 + 0.1,
                   y = PartiNet, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  labs(
    y = "Micrographs/second",
    x = "Dataset",
    fill = "Particle Picker"
  ) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 18),
    axis.title.x = element_text(margin = margin(t = 15)),
    axis.title.y = element_text(margin = margin(r = 15)),
    axis.text = element_text(size = 16),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 14),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    # Move legend slightly left
    legend.position = c(0.65, 0.9),   # adjust numbers (x, y)
    legend.justification = c("left", "top")
  )
 # ____________________________________________________________________________________________________



df <- comp_data %>%
  filter(dataset %in% c("MORC2"))
head(df)

df <- df %>% mutate(pics_per_sec = no_micrographs / seconds)

# Make dataset a factor so it's categorical
df <- df %>% 
  mutate(dataset = factor(dataset))

# Calculate speedup: PartiNet speed / crYOLO speed
speedup_df <- df %>%
  select(dataset, picker, pics_per_sec) %>%
  pivot_wider(names_from = picker, values_from = pics_per_sec) %>%  # wide format
  mutate(speedup = PartiNet / crYOLO)

# Add explicit position for cryOLO bars (since dodge moves them)
# We know there are 2 bars per group, width=0.7, so each bar is offset by 0.35
speedup_df <- speedup_df %>%
  mutate(
    dataset_num = as.numeric(dataset),
    cryo_x = dataset_num - 0.35/2,  # approx left bar position
    partinet_x = dataset_num - 0.35/2,
    label = paste0(round(speedup, 0), "× faster")
  )

ggplot(df, aes(x = dataset, y = pics_per_sec, fill = picker)) +
  geom_col(position = position_dodge2(padding = 0.0), width = 0.7, alpha = 0.8) +
  scale_fill_paletteer_d("nbapalettes::bulls") +
  
  # Vertical dashed line between tops
  geom_segment(data = speedup_df,
               aes(x = cryo_x, xend = partinet_x,
                   y = crYOLO, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  # Label directly above cryOLO bar
  geom_text(data = speedup_df,
            aes(x = cryo_x-0.2, y = crYOLO + 0.45 * max(PartiNet), label = label),
            inherit.aes = FALSE, vjust = -0.5, size = 6) +
  
  # Horizontal dash at top of vertical line
  geom_segment(data = speedup_df,
               aes(x = (cryo_x + partinet_x)/2 - 0.1,
                   xend = (cryo_x + partinet_x)/2 + 0.1,
                   y = PartiNet, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  labs(
    y = "Micrographs/second",
    x=NULL,
    fill = NULL
  ) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 18),
    axis.text = element_text(size = 16),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 14),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    legend.position = "bottom",       # move legend to bottom
    legend.direction = "horizontal",  # spread horizontally
    legend.justification = "center",  # center it
    legend.box = "horizontal"         # ensure box layout is horizontal
  )
# ____________________________________________________________________________
df <- comp_data %>%
  filter(dataset %in% c("11043"))
head(df)

df <- df %>% mutate(pics_per_sec = no_micrographs / seconds)

# Make dataset a factor so it's categorical
df <- df %>% 
  mutate(dataset = factor(dataset))

# Calculate speedup: PartiNet speed / crYOLO speed
speedup_df <- df %>%
  select(dataset, picker, pics_per_sec) %>%
  pivot_wider(names_from = picker, values_from = pics_per_sec) %>%  # wide format
  mutate(speedup = PartiNet / crYOLO)

# Add explicit position for cryOLO bars (since dodge moves them)
# We know there are 2 bars per group, width=0.7, so each bar is offset by 0.35
speedup_df <- speedup_df %>%
  mutate(
    dataset_num = as.numeric(dataset),
    cryo_x = dataset_num - 0.35/2,  # approx left bar position
    partinet_x = dataset_num - 0.35/2,
    label = paste0(round(speedup, 0), "× faster")
  )

ggplot(df, aes(x = dataset, y = pics_per_sec, fill = picker)) +
  geom_col(position = position_dodge2(padding = 0.0), width = 0.7, alpha = 0.8) +
  scale_fill_paletteer_d("nbapalettes::bulls") +
  
  # Vertical dashed line between tops
  geom_segment(data = speedup_df,
               aes(x = cryo_x, xend = partinet_x,
                   y = crYOLO, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  # Label directly above cryOLO bar
  geom_text(data = speedup_df,
            aes(x = cryo_x-0.15, y = crYOLO + 0.15 * max(PartiNet), label = label),
            inherit.aes = FALSE, vjust = -0.5, size = 6) +
  
  # Horizontal dash at top of vertical line
  geom_segment(data = speedup_df,
               aes(x = (cryo_x + partinet_x)/2 - 0.1,
                   xend = (cryo_x + partinet_x)/2 + 0.1,
                   y = PartiNet, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  labs(
    y = "Micrographs/second",
    x=NULL,
    fill = NULL
  ) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 18),
    axis.text.x = element_blank(),
    axis.text = element_text(size = 16),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 14),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    legend.position = "bottom",       # move legend to bottom
    legend.direction = "horizontal",  # spread horizontally
    legend.justification = "center",  # center it
    legend.box = "horizontal"         # ensure box layout is horizontal
  )

# ____________________________________________________________________________
df <- comp_data %>%
  filter(dataset %in% c("12531"))
head(df)

df <- df %>% mutate(pics_per_sec = no_micrographs / seconds)

# Make dataset a factor so it's categorical
df <- df %>% 
  mutate(dataset = factor(dataset))

# Calculate speedup: PartiNet speed / crYOLO speed
speedup_df <- df %>%
  select(dataset, picker, pics_per_sec) %>%
  pivot_wider(names_from = picker, values_from = pics_per_sec) %>%  # wide format
  mutate(speedup = PartiNet / crYOLO)

# Add explicit position for cryOLO bars (since dodge moves them)
# We know there are 2 bars per group, width=0.7, so each bar is offset by 0.35
speedup_df <- speedup_df %>%
  mutate(
    dataset_num = as.numeric(dataset),
    cryo_x = dataset_num - 0.35/2,  # approx left bar position
    partinet_x = dataset_num - 0.35/2,
    label = paste0(round(speedup, 0), "× faster")
  )

ggplot(df, aes(x = dataset, y = pics_per_sec, fill = picker)) +
  geom_col(position = position_dodge2(padding = 0.0), width = 0.7, alpha = 0.8) +
  scale_fill_paletteer_d("nbapalettes::bulls") +
  
  # Vertical dashed line between tops
  geom_segment(data = speedup_df,
               aes(x = cryo_x, xend = partinet_x,
                   y = crYOLO, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  # Label directly above cryOLO bar
  geom_text(data = speedup_df,
            aes(x = cryo_x-0.15, y = crYOLO + 0.15 * max(PartiNet), label = label),
            inherit.aes = FALSE, vjust = -0.5, size = 6) +
  
  # Horizontal dash at top of vertical line
  geom_segment(data = speedup_df,
               aes(x = (cryo_x + partinet_x)/2 - 0.1,
                   xend = (cryo_x + partinet_x)/2 + 0.1,
                   y = PartiNet, yend = PartiNet),
               inherit.aes = FALSE, colour = "black", linewidth = 0.8, linetype = "dashed") +
  
  labs(
    y = "Micrographs/second",
    x=NULL,
    fill = NULL
  ) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 18),
    axis.text.x = element_blank(),
    axis.text = element_text(size = 16),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 14),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    legend.position = "bottom",       # move legend to bottom
    legend.direction = "horizontal",  # spread horizontally
    legend.justification = "center",  # center it
    legend.box = "horizontal"         # ensure box layout is horizontal
  )

# ----------------------------
library(ggplot2)
library(dplyr)
library(paletteer)
library(tidyverse)

comp_data <- read_csv("data/picking_speed.csv") 

# Include all datasets
df <- comp_data %>%
  filter(dataset %in% c("10089", "10215", "MORC2", "11043", "12531"))

# Calculate pics per second
df <- df %>% mutate(pics_per_sec = no_micrographs / seconds)

# Make dataset a factor so it's categorical
df <- df %>% 
  mutate(dataset = factor(dataset, levels = c("10089", "10215", "MORC2", "11043", "12531")))

# Calculate speedup for each dataset
speedup_df <- df %>%
  select(dataset, picker, pics_per_sec) %>%
  pivot_wider(names_from = picker, values_from = pics_per_sec) %>%
  mutate(speedup = PartiNet / crYOLO)

# Add positions for annotations
speedup_df <- speedup_df %>%
  mutate(
    dataset_num = as.numeric(dataset),
    cryo_x = dataset_num - 0.175,  # left bar position
    partinet_x = dataset_num - 0.175,  # right bar position
    label = paste0(round(speedup, 1), "×")
  )

ggplot(df, aes(x = dataset, y = pics_per_sec, fill = picker)) +
  geom_col(position = position_dodge2(padding = 0.1), width = 0.7, alpha = 0.8) +
  scale_fill_paletteer_d("nbapalettes::bulls") +
  
  # Vertical dashed line between tops
  # geom_segment(data = speedup_df,
               # aes(x = cryo_x, xend = partinet_x,
              #     y = crYOLO, yend = PartiNet),
               #inherit.aes = FALSE, colour = "gray30", linewidth = 0.6, linetype = "dashed") +
  
  # Label above the line
  geom_text(data = speedup_df,
            aes(x = dataset_num, y = PartiNet, label = label),
            inherit.aes = FALSE, vjust = -0.8, size = 8) +
  
  labs(
    y = "Micrographs/second",
    x = "Dataset",
    fill = ""
  ) +
  theme_minimal() +
  theme(
    axis.title = element_text(size = 20),
    axis.title.x = element_text(margin = margin(t = 15)),
    axis.title.y = element_text(margin = margin(r = 15)),
    axis.text = element_text(size = 20),
    legend.title = element_text(size = 16),
    legend.text = element_text(size = 20),
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    legend.position = "top",
    legend.justification = "center"
  )
