#!/bin/bash
# Submit the PartiNet v2 re-pick (scripts/partinet_v2_pick.sbatch) for every CryoPPP micrograph set.
cd "$(dirname "$0")/.."
for SET in ${SETS:-10017 10081 10093 10345 10389A 10389B 10532 11056}; do
  sbatch --parsable --export=ALL,SET=$SET -o logs/partinet_v2_$SET.%j.out -e logs/partinet_v2_$SET.%j.err \
    --job-name=partinet_v2_$SET scripts/partinet_v2_pick.sbatch | sed "s/^/$SET /"
done
