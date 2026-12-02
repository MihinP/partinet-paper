#!/bin/bash
#SBATCH --job-name=du_quota
#SBATCH --partition=regular
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --time=0-02:00:00
#SBATCH -o /vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/logs/%x_%j.out
# Size of each top-level entry in the 5 TB quota dir (read-only), plus the P28 project's biggest jobs.
Q=/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m
cd $Q
ls -1A | xargs -P 16 -I{} du -s --block-size=1G {} 2>/dev/null | sort -n | tail -30 > /tmp/du_top_$SLURM_JOB_ID.txt
echo "== top-level (GB)"; cat /tmp/du_top_$SLURM_JOB_ID.txt
echo "== CS-20241113-partinetcomparison biggest jobs (GB)"
cd $Q/CS-20241113-partinetcomparison && ls -1 | xargs -P 16 -I{} du -s --block-size=1G {} 2>/dev/null | sort -n | tail -40
echo DU_DONE
