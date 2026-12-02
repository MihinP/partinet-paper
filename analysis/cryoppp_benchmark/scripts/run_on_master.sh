#!/bin/bash
# Run a Python script (plus args) inside the live CryoSPARC master Apptainer.
# Usage: scripts/run_on_master.sh scripts/<script>.py [args...]
set -euo pipefail

source "${HOME}/.cryosparc/master_config.sh"
MASTER_JOBID="${MASTER_JOBID:-}"
if [[ -z "$MASTER_JOBID" ]]; then
  MASTER_JOBID=$(squeue -u "$USER" -h -o '%i %j' | awk '/cryosparc/ {print $1; exit}')
fi
if [[ -z "$MASTER_JOBID" ]]; then
  echo "No cryosparc Slurm job found for $USER. Start OOD CryoSPARC or set MASTER_JOBID." >&2
  exit 1
fi
SCRIPT=$(readlink -f "$1"); shift
ARGS=$(printf '%q ' "$@")
PY=/opt/cryosparc_master/deps/anaconda/envs/cryosparc_master_env/bin/python
echo "MASTER_JOBID=$MASTER_JOBID SCRIPT=$SCRIPT ARGS=$ARGS" >&2

srun --jobid="$MASTER_JOBID" --overlap bash -lc "
set -euo pipefail
source \"\$HOME/.cryosparc/master_config.sh\"
module load apptainer/1.4.1
apptainer exec instance://cryosparc $PY $SCRIPT $ARGS
"
