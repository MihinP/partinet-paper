#!/bin/bash
# Build + queue each dataset's partinet_v2 tree once its PartiNet v2 star(s) exist.
# Gives up on a dataset if its Slurm pick job(s) have left the queue without a star.
cd "$(dirname "$0")/.."
S=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/partinet_star_files_v2/conf_0.1
declare -A SETS=([10081]="10081" [10093]="10093" [10345]="10345" [10389]="10389A 10389B" [10532]="10532" [11056]="11056")
todo="10081 10093 10345 10389 10532 11056"
while [ -n "$todo" ]; do
  left=""
  for ds in $todo; do
    ok=1; for s in ${SETS[$ds]}; do [ -s "$S/$s.star" ] || ok=0; done
    if [ $ok = 1 ]; then
      echo "$(date +%m-%d_%H:%M) $ds stars ready: $(for s in ${SETS[$ds]}; do grep -c '\.mrc' $S/$s.star; done | tr '\n' ' ')"
      cp "${ds}_v2_manifest.json" "logs/${ds}_v2_manifest.before_partinet_v2.json"
      scripts/run_on_master.sh scripts/build_dataset_v2.py $ds build partinet_v2 > logs/build_v2_partinet_v2_$ds.log 2>&1 \
        && scripts/run_on_master.sh scripts/build_dataset_v2.py $ds queue partinet_v2 > logs/queue_v2_partinet_v2_$ds.log 2>&1
      echo "   $ds build/queue exit=$? created=$(grep -c 'created J' logs/build_v2_partinet_v2_$ds.log) $(awk '{print $NF}' logs/queue_v2_partinet_v2_$ds.log | sort | uniq -c | tr '\n' ' ')"
    elif ! squeue -u "$USER" -h -o %j | grep -q "^partinet_v2_${ds}"; then
      echo "$(date +%m-%d_%H:%M) $ds pick job(s) gone but star missing -> skipped (see logs/partinet_v2_${ds}*)"
    else
      left="$left $ds"
    fi
  done
  todo=$(echo $left)
  [ -n "$todo" ] && sleep 300
done
echo done
