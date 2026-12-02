#!/bin/bash
# Submit the MORC2 model-building chain: hand check -> ModelAngelo (GPU) -> metrics -> aggregate.
set -euo pipefail
D=/vast/projects/revisions_partinet/modelangelo_modelbuilding/morc2; cd $D/scripts
NSEARCH=${NSEARCH:-200}
PICKERS=$(tail -n+2 $D/config.tsv | cut -f1)
H=$(sbatch --parsable 00_hand_check.sbatch $NSEARCH)
echo "--- submitted $(date)  handcheck=$H (search $NSEARCH)" | tee -a $D/logs/job_ids.txt
M=""
for P in $PICKERS; do
  A=$(sbatch --parsable -J morc2_mb_ma_$P --dependency=afterok:$H 01_modelangelo.sbatch $P)
  B=$(sbatch --parsable -J morc2_mb_metrics_$P --dependency=afterok:$A 02_metrics.sbatch $P)
  echo "$P modelangelo=$A metrics=$B" | tee -a $D/logs/job_ids.txt; M="$M:$B"
done
C=$(sbatch --parsable --dependency=afterok$M 03_aggregate.sbatch); echo "aggregate=$C" | tee -a $D/logs/job_ids.txt
