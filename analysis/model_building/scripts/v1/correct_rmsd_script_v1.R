library(ggplot2)
library(dplyr)
library(tidyr)
library(viridis)
library(showtext)
library(patchwork)
font_add_google("Roboto", "roboto")
showtext_auto()

# ---- Functions ----

# Read CIF data
read_cif_data <- function(file_path) {
  lines <- readLines(file_path)
  atom_lines <- lines[grepl("^ATOM", lines)]
  
  parsed_lines <- strsplit(atom_lines, "\\s+")
  max_cols <- max(sapply(parsed_lines, length))
  
  parsed_lines <- lapply(parsed_lines, function(x) c(x, rep(NA, max_cols - length(x))))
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

# Process confidence data
process_model_data <- function(cif_file, model_name) {
  data <- read_cif_data(cif_file)
  data %>%
    filter(label_atom_id == "CA") %>%
    group_by(auth_seq_id, label_comp_id, auth_asym_id) %>%
    summarise(confidence = mean(score, na.rm = TRUE), .groups = 'drop') %>%
    arrange(auth_seq_id) %>%
    mutate(model = model_name)
}

# Read RMSD data
read_rmsd_data <- function(rmsd_file, model_name) {
  lines <- readLines(rmsd_file)
  data_lines <- lines[!grepl("^Backbone RMSD header", lines)]
  
  rmsd_data <- data.frame(residue_number = integer(), rmsd = numeric(), stringsAsFactors = FALSE)
  
  for (line in data_lines) {
    if (grepl(":", line)) {
      parts <- strsplit(line, ":")[[1]]
      residue_num <- as.numeric(trimws(parts[1]))
      rmsd_val <- trimws(parts[2])
      rmsd_val <- ifelse(rmsd_val == "None", NA, as.numeric(rmsd_val))
      rmsd_data <- rbind(rmsd_data, data.frame(residue_number = residue_num, rmsd = rmsd_val))
    }
  }
  rmsd_data$model <- model_name
  return(rmsd_data)
}

# ---- Main function to generate plots per protein ----
plot_protein_data <- function(protein_name, data_dir) {
  pickers <- c("PartiNet", "Topaz", "crYOLO")
  
  # Process confidence data
  confidence_list <- lapply(pickers, function(picker) {
    cif_file <- list.files(
      path = data_dir,
      pattern = paste0(protein_name, "_", picker, ".*_sequence\\.cif$"),
      full.names = TRUE,
      recursive = TRUE
    )
    if(length(cif_file) == 0) stop(paste("CIF file not found for", protein_name, picker))
    process_model_data(cif_file[1], picker)  # take first match
  })
  combined_conf <- bind_rows(confidence_list)
  
  # Complete residue grid
  complete_range <- seq(min(combined_conf$auth_seq_id), max(combined_conf$auth_seq_id))
  complete_grid <- expand.grid(auth_seq_id = complete_range, model = pickers, stringsAsFactors = FALSE)
  combined_conf <- complete_grid %>% left_join(combined_conf, by = c("auth_seq_id", "model"))
  
  # Process RMSD data
  rmsd_list <- lapply(pickers, function(picker) {
    rmsd_file <- list.files(
      path = data_dir,
      pattern = paste0(".*rmsd_", protein_name, "_", picker),
      full.names = TRUE,
      recursive = TRUE
    )
    if(length(rmsd_file) == 0) stop(paste("RMSD file not found for", protein_name, picker))
    read_rmsd_data(rmsd_file[1], picker)
  })
  combined_rmsd <- bind_rows(rmsd_list)
  
  # Confidence plot
  conf_plot <- ggplot(combined_conf, aes(x = auth_seq_id, y = model, fill = confidence)) +
    geom_tile(height = 0.8) +
    scale_fill_viridis_c(option = "magma", na.value = "gray90", name = "Confidence") +
    scale_x_continuous(expand = c(0, 0)) +
    scale_y_discrete(expand = c(0, 0)) +
    labs(
      y=NULL
    ) +
    guides(fill = guide_colourbar(barwidth = 0.7, barheight = 9,  # Match subplot height
                                  title.position = "left",
                                  title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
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
  
  # RMSD plot
  rmsd_plot <- ggplot(combined_rmsd, aes(x = residue_number, y = model, fill = rmsd)) +
    geom_tile(height = 0.8) +
    scale_fill_viridis_c(option = "mako", na.value = "gray90", name = "RMSD (Å)", trans = "log10") +
    scale_x_continuous(expand = c(0, 0)) +
    scale_y_discrete(expand = c(0, 0)) +
    labs(
      y="",
      x= "Residue number"
    ) +
    guides(fill = guide_colourbar(barwidth = 0.7, barheight = 9,  # Match subplot height
                                  title.position = "left",
                                  title.theme = element_text(angle = 90, vjust = 0.5, hjust = 0.5))) +
    theme_minimal() +
    theme(
      panel.grid = element_blank(),
      axis.text.x = element_text(angle = 45, hjust = 1, size = 12),  # Show x-axis text on bottom plot
      axis.title.x = element_text(size=14,margin = margin(t = 15)),
      axis.text.y = element_text(size = 12),
      axis.title.y = element_text(size = 14, margin = margin(r = 15)),
      legend.position = "right",
      panel.spacing = unit(0, "lines"),
      aspect.ratio = 0.35,
      text = element_text(family = "roboto"),
      plot.margin = margin(10, 10, 0, 10)  # Remove bottom margin
    )
  
  # Stack plots
  stacked_plot <- conf_plot / rmsd_plot
  return(stacked_plot)
}

# ---- Generate plots ----
data_dir <- "C:/Users/mihinp/Documents/Github/paper_Partinet/PartiNet_data/correct_rmsd"
aldolase_plot <- plot_protein_data("aldolase", data_dir)
tcda1_plot <- plot_protein_data("tcda1", data_dir)

# Display plots
print(aldolase_plot)
print(tcda1_plot)

install.packages("svglite")
library(svglite)
ggsave(filename = "tcda1_rmsd.svg", plot = tcda1_plot)
ggsave(filename = "aldolase_rmsd.svg", plot = aldolase_plot)
