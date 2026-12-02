library(ggplot2)
library(dplyr)
library(tidyr)
library(viridis)
library(showtext)
library(paletteer)
library(ggsci)
library(ggExtra)
library(cowplot)
library(patchwork)

font_add_google("Roboto", "roboto")
showtext_auto()

# Confidence CIF files
confidence_files <- list(
  PartiNet = "tcda1_rmsd/tcda1_PartiNet_flipped_v1.0.1_sequence.cif",
  Topaz    = "tcda1_rmsd/tcda1_Topaz_v1.0.1_sequence.cif",
  crYOLO   = "tcda1_rmsd/tcda1_crYOLO_v1.0.1_sequence.cif"
)

# RMSD files
rmsd_files <- list(
  PartiNet = "correct_rmsd/tcda1_PartiNet_v1.0.1_uniprot_sequence_chimerax/rmsd_tcda1_PartiNet",
  Topaz    = "tcda1_rmsd/topaz_rmsd",
  crYOLO   = "tcda1_rmsd/cryolo_rmsd"
)

# Q-score files with chain IDs
qscore_files <- list(
  PartiNet = list(file = "tcda1_rmsd/tcda1_partinet_qscore.txt", chain = "Aa"),
  Topaz    = list(file = "tcda1_rmsd/tcda1_topaz_qscore.txt", chain = "Aa"),
  crYOLO   = list(file = "tcda1_rmsd/tcda1_cryolo_qscore.txt", chain = "Aa")
)
# ---------------------------
# Functions
# ---------------------------

# Read CIF
read_cif_data <- function(file_path) {
  lines <- readLines(file_path)
  atom_lines <- lines[grepl("^ATOM", lines)]
  
  parsed_lines <- strsplit(atom_lines, "\\s+")
  max_cols <- max(sapply(parsed_lines, length))
  
  parsed_lines <- lapply(parsed_lines, function(x) {
    c(x, rep(NA, max_cols - length(x)))
  })
  
  data_matrix <- do.call(rbind, parsed_lines)
  
  data <- data.frame(
    group_PDB = data_matrix[, 1],
    id = as.numeric(data_matrix[, 2]),
    type_symbol = data_matrix[, 3],
    label_atom_id = data_matrix[, 4],
    label_alt_id = data_matrix[, 5],
    label_comp_id = data_matrix[, 6],
    label_asym_id = data_matrix[, 7],
    label_entity_id = data_matrix[, 8],
    label_seq_id = as.numeric(data_matrix[, 9]),
    pdbx_PDB_ins_code = data_matrix[, 10],
    Cartn_x = as.numeric(data_matrix[, 11]),
    Cartn_y = as.numeric(data_matrix[, 12]),
    Cartn_z = as.numeric(data_matrix[, 13]),
    occupancy = as.numeric(data_matrix[, 14]),
    score = as.numeric(data_matrix[, 15]),
    auth_seq_id = as.numeric(data_matrix[, 16]),
    auth_asym_id = data_matrix[, 17],
    model_num = if(ncol(data_matrix) >= 18) as.numeric(data_matrix[, 18]) else 1,
    stringsAsFactors = FALSE
  )
  
  data <- data[!is.na(data$id), ]
  return(data)
}

process_model_data <- function(file_path, model_name) {
  data <- read_cif_data(file_path)
  data %>%
    filter(label_atom_id == "CA") %>%
    group_by(auth_seq_id, label_comp_id, auth_asym_id) %>%
    summarise(confidence = mean(score, na.rm = TRUE), .groups = 'drop') %>%
    arrange(auth_seq_id) %>%
    mutate(model = model_name)
}

read_rmsd_data <- function(file_path, model_name) {
  lines <- readLines(file_path)
  data_lines <- lines[!grepl("^Backbone RMSD header", lines)]
  
  rmsd_data <- data.frame(residue_number = integer(),
                          rmsd = numeric(),
                          stringsAsFactors = FALSE)
  
  for (line in data_lines) {
    if (grepl(":", line)) {
      parts <- strsplit(line, ":")[[1]]
      residue_num <- as.numeric(trimws(parts[1]))
      rmsd_val <- trimws(parts[2])
      rmsd_val <- ifelse(rmsd_val == "None", NA, as.numeric(rmsd_val))
      rmsd_data <- rbind(rmsd_data, data.frame(residue_number = residue_num,
                                               rmsd = rmsd_val))
    }
  }
  
  rmsd_data$model <- model_name
  return(rmsd_data)
}

read_qscore_data <- function(file, chain_id, model_name) {
  # Read CSV file
  df <- read.csv(file, header = TRUE, stringsAsFactors = FALSE)
  
  # Filter by chain
  df_chain <- df[df$Chain == chain_id, ]
  
  # Keep only residue number + Qavg
  processed <- df_chain %>%
    select(Number, Qavg) %>%
    rename(auth_seq_id = Number, qscore = Qavg) %>%
    mutate(model = model_name)
  
  return(processed)
}

# ---------------------------
# Read and process all files
# ---------------------------

# Confidence
confidence_list <- mapply(process_model_data, confidence_files, names(confidence_files), SIMPLIFY = FALSE)
combined_confidence <- bind_rows(confidence_list)

# RMSD
rmsd_list <- mapply(read_rmsd_data, rmsd_files, names(rmsd_files), SIMPLIFY = FALSE)
combined_rmsd <- bind_rows(rmsd_list)

# Q-score
qscore_list <- mapply(function(x, model) read_qscore_data(x$file, x$chain, model),
                      qscore_files, names(qscore_files), SIMPLIFY = FALSE)
combined_qscore <- bind_rows(qscore_list)

# ---------------------------
# Complete grids for missing data
# ---------------------------
complete_residue_range <- seq(min(combined_rmsd$residue_number, na.rm = TRUE),
                              max(combined_rmsd$residue_number, na.rm = TRUE))
model_names <- names(confidence_files)

combined_confidence_with_nas <- expand.grid(
  auth_seq_id = complete_residue_range,
  model = model_names,
  stringsAsFactors = FALSE
) %>% left_join(combined_confidence, by = c("auth_seq_id", "model"))

qscore_grid <- expand.grid(
  auth_seq_id = complete_residue_range,
  model = model_names,
  stringsAsFactors = FALSE
) %>% left_join(combined_qscore, by = c("auth_seq_id", "model"))

# ---------------------------
# Plots (unchanged formatting)
# ---------------------------

confidence_plot <- ggplot(combined_confidence_with_nas, aes(x = auth_seq_id, y = model, fill = confidence)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "magma", na.value = "gray90", name = "Confidence") +
  scale_x_continuous(expand = c(0, 0), 
                     breaks = seq(0, max(combined_rmsd$residue_number, na.rm = TRUE), by = 50),
                     limits = c(min(combined_rmsd$residue_number, na.rm = TRUE), 
                                max(combined_rmsd$residue_number, na.rm = TRUE))) +
  scale_y_discrete(expand = c(0, 0)) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,
                                title.position = "left",
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
  labs(y="") +
  theme_minimal() +
  theme(panel.grid = element_blank(),
        axis.text.x = element_blank(),
        axis.title.x = element_blank(),
        axis.text.y = element_text(size = 12),
        axis.title.y = element_text(size = 14, margin = margin(r = 15)),
        legend.position = "right",
        panel.spacing = unit(0, "lines"),
        aspect.ratio = 0.35,
        text = element_text(family = "roboto"),
        plot.margin = margin(10, 10, 0, 10))

rmsd_plot <- ggplot(combined_rmsd, aes(x = residue_number, y = model, fill = rmsd)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "mako", na.value = "gray90", name = "RMSD (Å)",
                       trans = "log10", breaks = c(0.25,0.5,1,2,4,8,16)) +
  scale_x_continuous(expand = c(0, 0),
                     breaks = seq(0, max(combined_rmsd$residue_number, na.rm = TRUE), by = 50)) +
  scale_y_discrete(expand = c(0, 0)) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,
                                title.position = "left",
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
  labs(y="", x= "Residue number") +
  theme_minimal() +
  theme(panel.grid = element_blank(),
        axis.text.x = element_blank(),
        axis.title.x = element_blank(),
        axis.text.y = element_text(size = 12),
        axis.title.y = element_text(size = 14, margin = margin(r = 15)),
        legend.position = "right",
        panel.spacing = unit(0, "lines"),
        aspect.ratio = 0.35,
        text = element_text(family = "roboto"),
        plot.margin = margin(10, 10, 0, 10))

qscore_plot <- ggplot(qscore_grid, aes(x = auth_seq_id, y = model, fill = qscore)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "plasma", na.value = "gray90", name = "Q-score", limits=c(0,1)) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,
                                title.position = "left",
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
  scale_x_continuous(expand = c(0, 0),
                     breaks = seq(0, max(combined_rmsd$residue_number, na.rm = TRUE), by = 500)) +
  scale_y_discrete(expand = c(0, 0)) +
  labs(x = "Residue Number", y = "") +
  theme_minimal() +
  theme(panel.grid = element_blank(),
        axis.text.x = element_text(angle = 45, hjust = 1, size = 12),
        axis.title.x = element_text(size = 14, margin = margin(t = 15)),
        axis.text.y = element_text(size = 12),
        axis.title.y = element_text(size = 14, margin = margin(r = 15)),
        legend.position = "right",
        aspect.ratio = 0.35,
        text = element_text(family = "roboto"),
        plot.margin = margin(10, 10, 0, 10))

# ---------------------------
# Stack plots
# ---------------------------
stacked_plot_all <- confidence_plot / rmsd_plot / qscore_plot
print(stacked_plot_all)

# ---------------------------
# Summary statistics
# ---------------------------

library(psych) # for describe()

# Confidence stats
confidence_stats <- combined_confidence_with_nas %>%
  group_by(model) %>%
  summarise(
    n = sum(!is.na(confidence)),
    mean = mean(confidence, na.rm = TRUE),
    median = median(confidence, na.rm = TRUE),
    sd = sd(confidence, na.rm = TRUE),
    min = min(confidence, na.rm = TRUE),
    max = max(confidence, na.rm = TRUE)
  )

# RMSD stats
rmsd_stats <- combined_rmsd %>%
  group_by(model) %>%
  summarise(
    n = sum(!is.na(rmsd)),
    mean = mean(rmsd, na.rm = TRUE),
    median = median(rmsd, na.rm = TRUE),
    sd = sd(rmsd, na.rm = TRUE),
    min = min(rmsd, na.rm = TRUE),
    max = max(rmsd, na.rm = TRUE)
  )

# Q-score stats
qscore_stats <- qscore_grid %>%
  group_by(model) %>%
  summarise(
    n = sum(!is.na(qscore)),
    mean = mean(qscore, na.rm = TRUE),
    median = median(qscore, na.rm = TRUE),
    sd = sd(qscore, na.rm = TRUE),
    min = min(qscore, na.rm = TRUE),
    max = max(qscore, na.rm = TRUE)
  )

# Print results
print(confidence_stats)
print(rmsd_stats)
print(qscore_stats)
