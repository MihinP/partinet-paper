#!/bin/bash
# Run queue_remove_duplicates.py inside the live CryoSPARC master.
set -euo pipefail
source "${HOME}/.cryosparc/master_config.sh"
PHASE="${1:-phase1}"

MASTER_JOBID="${MASTER_JOBID:-}"
if [[ -z "$MASTER_JOBID" ]]; then
  MASTER_JOBID=$(squeue -u "$USER" -h -o '%i %j' | awk '/cryosparc/ {print $1; exit}')
fi
if [[ -z "$MASTER_JOBID" ]]; then
  echo "No cryosparc Slurm job found." >&2
  exit 1
fi
echo "MASTER_JOBID=$MASTER_JOBID PHASE=$PHASE"

SCRIPT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/scripts/queue_remove_duplicates.py
PY=/opt/cryosparc_master/deps/anaconda/envs/cryosparc_master_env/bin/python

srun --jobid="$MASTER_JOBID" --overlap bash -lc "
set -euo pipefail
source \"\$HOME/.cryosparc/master_config.sh\"
module load apptainer/1.4.1
apptainer exec instance://cryosparc $PY $SCRIPT $PHASE
"
