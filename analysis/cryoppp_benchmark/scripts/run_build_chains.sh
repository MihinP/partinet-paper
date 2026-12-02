#!/bin/bash
# Run build_picker_chains.py inside the live CryoSPARC master Apptainer.
set -euo pipefail

source "${HOME}/.cryosparc/master_config.sh"
echo "license set: ${CRYOSPARC_LICENSE_ID:+yes}"

MASTER_JOBID="${MASTER_JOBID:-}"
if [[ -z "$MASTER_JOBID" ]]; then
  MASTER_JOBID=$(squeue -u "$USER" -h -o '%i %j' | awk '/cryosparc/ {print $1; exit}')
fi
if [[ -z "$MASTER_JOBID" ]]; then
  echo "No cryosparc Slurm job found for $USER. Start OOD CryoSPARC or set MASTER_JOBID." >&2
  squeue -u "$USER"
  exit 1
fi
echo "MASTER_JOBID=$MASTER_JOBID"

SCRIPT=/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/scripts/build_picker_chains.py
PY=/opt/cryosparc_master/deps/anaconda/envs/cryosparc_master_env/bin/python

srun --jobid="$MASTER_JOBID" --overlap bash -lc "
set -euo pipefail
source \"\$HOME/.cryosparc/master_config.sh\"
module load apptainer/1.4.1
apptainer instance list
apptainer exec instance://cryosparc $PY $SCRIPT
"
