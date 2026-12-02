# Read-only: GSFSC resolution (CryoSPARC's reported 'final' = corrected FSC 0.143) for the three NU-refine jobs.
# Run on the live master via srun --overlap + apptainer exec instance://cryosparc (see CRYOSPARC_API_HANDOVER.md)
import sys
sys.path.insert(0, '/opt/cryosparc_master')
from cryosparc_compute import client
cli = client.CommandClient(host='localhost', port=39102)
out = sys.argv[1]
with open(out, 'w') as fh:
    fh.write('cs_job\tgsfsc_final_A\tgsfsc_loosemask_A\tgsfsc_tightmask_A\tgsfsc_nomask_A\n')
    for j in tuple(sys.argv[3].split(',')):
        doc = cli.get_job(sys.argv[2], j)
        fi = next(g['latest_summary_stats']['fsc_info'] for g in doc['output_result_groups']
                  if 'fsc_info' in (g.get('latest_summary_stats') or {}))
        fh.write(f"{j}\t{fi['radwn_final_A']:.3f}\t{fi['radwn_loosemask_A']:.3f}\t{fi['radwn_tightmask_A']:.3f}\t{fi['radwn_nomask_A']:.3f}\n")
