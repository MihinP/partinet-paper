library(ggplot2)
library(dplyr)
library(tidyr)
library(viridis)
library(showtext)
library(paletteer)
font_add_google("Roboto", "roboto")
showtext_auto()
library(ggsci)
library(ggExtra)
library(cowplot)

# Your existing read_cif_data function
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

# Process your data (assuming you have the CIF files)
process_model_data <- function(file_path, model_name) {
  data <- read_cif_data(file_path)
  processed <- data %>%
    filter(label_atom_id == "CA") %>%
    group_by(auth_seq_id, label_comp_id, auth_asym_id) %>%
    summarise(confidence = mean(score, na.rm = TRUE),
              .groups = 'drop') %>%
    arrange(auth_seq_id) %>%
    mutate(model = model_name)
  return(processed)
}

# Read and process all models (update file paths as needed)
partinet_confidence <- process_model_data("modelangelo/partinet_confidence.cif", "PartiNet")
topaz_confidence <- process_model_data("modelangelo/topaz_confidence.cif", "Topaz")
cryolo_confidence <- process_model_data("modelangelo/cryolo_confidence.cif", "crYOLO")

# Combine datasets
combined_confidence <- bind_rows(partinet_confidence, topaz_confidence, cryolo_confidence)

# Calculate summary statistics
summary_stats <- combined_confidence %>%
  group_by(model) %>%
  summarise(
    mean_confidence = round(mean(confidence, na.rm = TRUE), 3),
    median_confidence = round(median(confidence, na.rm = TRUE), 3),
    min_residue = min(auth_seq_id, na.rm = TRUE),
    max_residue = max(auth_seq_id, na.rm = TRUE),
    n_residues_modeled = n(),
    .groups = 'drop'
  )

# Print summary statistics
print("Model Comparison Summary:")
print(summary_stats)

# Extract colors as character vector
col_vector <- as.character(paletteer_d("ggsci::default_gsea"))

# Create a continuous color ramp function
colour_c <- colorRampPalette(col_vector)



# Function to read RMSD files
read_rmsd_data <- function(file_path, model_name) {
  lines <- readLines(file_path)
  
  # Skip header lines and process data
  data_lines <- lines[!grepl("^Backbone RMSD header", lines)]
  
  # Parse the data
  rmsd_data <- data.frame(
    residue_number = integer(),
    rmsd = numeric(),
    stringsAsFactors = FALSE
  )
  
  for (line in data_lines) {
    if (grepl(":", line)) {
      parts <- strsplit(line, ":")[[1]]
      residue_num <- as.numeric(trimws(parts[1]))
      rmsd_val <- trimws(parts[2])
      
      # Convert "None" to NA, otherwise convert to numeric
      if (rmsd_val == "None") {
        rmsd_val <- NA
      } else {
        rmsd_val <- as.numeric(rmsd_val)
      }
      
      rmsd_data <- rbind(rmsd_data, data.frame(
        residue_number = residue_num,
        rmsd = rmsd_val
      ))
    }
  }
  
  # Add model name
  rmsd_data$model <- model_name
  return(rmsd_data)
}

# Read data for all three models (update file paths as needed)
partinet_rmsd <- read_rmsd_data("modelangelo/partinet_rmsd", "PartiNet")
topaz_rmsd <- read_rmsd_data("modelangelo/Topaz_rmsd", "Topaz")
cryolo_rmsd <- read_rmsd_data("modelangelo/cryolo_rmsd", "crYOLO")

# Combine all datasets
combined_rmsd <- bind_rows(partinet_rmsd, topaz_rmsd, cryolo_rmsd)


# Load required library for stacking plots
library(patchwork)
# Create complete residue grid for all models
complete_residue_range <- seq(min(combined_rmsd$residue_number, na.rm = TRUE), 
                              max(combined_rmsd$residue_number, na.rm = TRUE))
model_names <- c("PartiNet", "Topaz", "crYOLO")
complete_grid <- expand.grid(
  auth_seq_id = complete_residue_range,
  model = model_names,
  stringsAsFactors = FALSE
)
# Then left_join your confidence data
combined_confidence_with_nas <- complete_grid %>%
  left_join(combined_confidence, by = c("auth_seq_id", "model"))
# Create the confidence plot (top)
confidence_plot <- ggplot(combined_confidence_with_nas, aes(x = auth_seq_id, y = model, fill = confidence)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "magma", 
                       na.value = "gray90",  # Add gray for NA values
                       name = "Confidence") +
  scale_x_continuous(expand = c(0, 0), 
                     breaks = seq(0, max(combined_rmsd$residue_number, na.rm = TRUE), by = 50),
                     limits = c(min(combined_rmsd$residue_number, na.rm = TRUE), 
                                max(combined_rmsd$residue_number, na.rm = TRUE))) +
  scale_y_discrete(expand = c(0, 0)) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,  # Match subplot height
                                title.position = "left",
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
  labs(
    y=""
  ) +
  theme_minimal() +
  theme(
    panel.grid = element_blank(),
    axis.text.x = element_blank(),  # Remove x-axis text from top plot
    axis.title.x = element_blank(), # Remove x-axis title from top plot
    axis.text.y = element_text(size = 12),
    axis.title.y = element_text(size = 14, margin = margin(r = 15)),
    legend.position = "right",
    panel.spacing = unit(0, "lines"),
    aspect.ratio = 0.35,
    text = element_text(family = "roboto"),
    plot.margin = margin(10, 10, 0, 10)  # Remove bottom margin
  )
# Create the RMSD plot (bottom)
rmsd_plot <- ggplot(combined_rmsd, aes(x = residue_number, y = model, fill = rmsd)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "mako", 
                       na.value = "gray90",
                       name = "RMSD (Å)",
                       trans = "log10",
                       breaks = c(0.25, 0.5, 1, 2, 4, 8, 16)) +
  scale_x_continuous(expand = c(0, 0), 
                     breaks = seq(0, max(combined_rmsd$residue_number, na.rm = TRUE), by = 50)) +
  scale_y_discrete(expand = c(0, 0)) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,  # Match subplot height
                                title.position = "left",
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
  labs(
    y="",
    x= "Residue number"
  ) +
  theme_minimal() +
  theme(
    panel.grid = element_blank(),
    axis.text.x = element_blank(),  # Remove x-axis text from top plot
    axis.title.x = element_blank(), # Remove x-axis title from top plot
    axis.text.y = element_text(size = 12),
    axis.title.y = element_text(size = 14, margin = margin(r = 15)),
    legend.position = "right",
    panel.spacing = unit(0, "lines"),
    aspect.ratio = 0.35,
    text = element_text(family = "roboto"),
    plot.margin = margin(10, 10, 0, 10)  # Remove bottom margin
  )


# Calculate mean RMSD for each model
rmsd_summary <- combined_rmsd %>%
  group_by(model) %>%
  summarise(
    mean_rmsd = round(mean(rmsd, na.rm = TRUE), 3),
    median_rmsd = round(median(rmsd, na.rm = TRUE), 3),
    min_rmsd = round(min(rmsd, na.rm = TRUE), 3),
    max_rmsd = round(max(rmsd, na.rm = TRUE), 3),
    sd_rmsd = round(sd(rmsd, na.rm = TRUE), 3),
    n_modeled_residues = sum(!is.na(rmsd)),
    total_residues = n(),
    coverage_percent = round((n_modeled_residues / total_residues) * 100, 1),
    .groups = 'drop'
  ) %>%
  arrange(mean_rmsd)  # Sort by best (lowest) mean RMSD

# Print the summary
print("RMSD Summary Statistics by Model:")
print(rmsd_summary)


# Function to read Q-score files
read_qscore_data <- function(file, chain_id, model_name) {
  lines <- readLines(file)
  # Remove dashed separator lines
  lines <- lines[!grepl("^-", lines)]
  
  # Read into dataframe
  txt <- textConnection(lines)
  df <- read.table(txt, header = TRUE, stringsAsFactors = FALSE)
  close(txt)
  
  # Filter by chain
  df_chain <- subset(df, Chain == chain_id)
  
  # Keep only residue number + Qavg
  processed <- df_chain %>%
    select(Number, Qavg) %>%
    rename(auth_seq_id = Number, qscore = Qavg) %>%
    mutate(model = model_name)
  
  return(processed)
}

partinet_qscore <- read_qscore_data("modelangelo/partinet_qscore.txt", "Aa", "PartiNet")
topaz_qscore    <- read_qscore_data("modelangelo/topaz_qscore.txt", "Ab", "Topaz")
cryolo_qscore   <- read_qscore_data("modelangelo/cryolo_qscore.txt", "A", "crYOLO")

combined_qscore <- bind_rows(partinet_qscore, topaz_qscore, cryolo_qscore)


# Build complete residue grid (so missing residues show as NA gray)
qscore_grid <- expand.grid(
  auth_seq_id = seq(min(combined_rmsd$residue_number, na.rm = TRUE),
                    max(combined_rmsd$residue_number, na.rm = TRUE)),
  model = unique(combined_qscore$model),
  stringsAsFactors = FALSE
) %>%
  left_join(combined_qscore, by = c("auth_seq_id", "model"))

# Heatmap plot
qscore_plot <- ggplot(qscore_grid, aes(x = auth_seq_id, y = model, fill = qscore)) +
  geom_tile(height = 0.8) +
  scale_fill_viridis_c(option = "plasma", 
                       na.value = "gray90",
                       name = "Q-score",
                       limits = c(0, 1)) +
  guides(fill = guide_colourbar(barwidth = 0.7, barheight = 10,  # Match subplot height
                                title.position = "left",
                                title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
  scale_x_continuous(expand = c(0, 0),
                     breaks = seq(0, max(combined_rmsd$residue_number, na.rm = TRUE), by = 50)) +
  scale_y_discrete(expand = c(0, 0)) +
  labs(x = "Residue Number", y = "") +
  theme_minimal() +
  theme(
    panel.grid = element_blank(),
    axis.text.x = element_text(angle = 45, hjust = 1, size = 12),
    axis.title.x = element_text(size = 14, margin = margin(t = 15)),
    axis.text.y = element_text(size = 12),
    axis.title.y = element_text(size = 14, margin = margin(r = 15)),
    legend.position = "right",
    aspect.ratio = 0.35,
    text = element_text(family = "roboto"),
    plot.margin = margin(10, 10, 0, 10)
  )

# Using patchwork
stacked_plot_all <- confidence_plot / rmsd_plot / qscore_plot
print(stacked_plot_all)

# Q-score summary statistics
qscore_summary <- combined_qscore %>%
  group_by(model) %>%
  summarise(
    mean_qscore   = round(mean(qscore, na.rm = TRUE), 3),
    median_qscore = round(median(qscore, na.rm = TRUE), 3),
    min_qscore    = round(min(qscore, na.rm = TRUE), 3),
    max_qscore    = round(max(qscore, na.rm = TRUE), 3),
    sd_qscore     = round(sd(qscore, na.rm = TRUE), 3),
    n_residues    = sum(!is.na(qscore)),
    total_residues = n(),
    coverage_percent = round((n_residues / total_residues) * 100, 1),
    .groups = 'drop'
  ) %>%
  arrange(desc(mean_qscore))  # Sort by best (highest) Q-score

# Print Q-score summary
print("Q-score Summary Statistics by Model:")
print(qscore_summary)
