"""Aggregate per-picker metrics into CSVs (with CryoSPARC GSFSC resolution) and plot."""
import sys, os, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

wd = sys.argv[1]
cfg = pd.read_csv(os.path.join(wd, 'config.tsv'), sep='\t')
hand = pd.read_csv(os.path.join(wd, 'maps', 'hand_check.tsv'), sep='\t').set_index('picker')
# GSFSC from the live CryoSPARC master (scripts/cs_resolution_query.py): radwn_final_A = reported resolution
csres = pd.read_csv(os.path.join(wd, 'cs_resolution.tsv'), sep='\t').set_index('cs_job')
ORDER = ['PartiNet', 'CryoTransformer', 'CryoSegNet']               # fixed colour order
COL = {'PartiNet': '#2a78d6', 'CryoTransformer': '#eb6834', 'CryoSegNet': '#1baf7a'}
N_SEQ = 364      # residues per aldolase subunit in the FASTA used for ModelAngelo (P00883)
N_CHAINS = 4

per_res, summ = [], []
for _, c in cfg.iterrows():
    p, j = c['picker'], c['cs_job']
    df = pd.read_csv(os.path.join(wd, 'metrics', f'{p}_per_residue.csv'))
    js = json.load(open(os.path.join(wd, 'metrics', f'{p}_summary.json')))
    res = float(csres.loc[j, 'gsfsc_final_A'])
    df.insert(1, 'cs_job', j)
    df.insert(2, 'gsfsc_resolution_A', res)
    per_res.append(df)
    on_chain = df[df.chain != 'Z']
    row = dict(picker=p, cs_job=j, map=c['map_sharp'],
               hand_flipped=hand.loc[p, 'chosen_hand'] == 'flipped',
               gsfsc_resolution_A=res,
               n_raw_fragments=js['n_raw_fragments'],
               n_residues_built=len(df), n_residues_on_6ALD_chains=len(on_chain),
               completeness_pct=round(100 * len(on_chain) / (N_SEQ * N_CHAINS), 1),
               rmsd_tetramer_pruned_A=js['tetramer_rmsd']['pruned'],
               rmsd_tetramer_all_A=js['tetramer_rmsd']['all'],
               n_pairs_tetramer_pruned=js['tetramer_rmsd']['n_pruned'],
               n_pairs_tetramer_all=js['tetramer_rmsd']['n_all'])
    for ch in 'ABCD':
        cr = js['chain_rmsd'].get(ch, {})
        row[f'rmsd_chain{ch}_pruned_A'] = cr.get('pruned')
        row[f'rmsd_chain{ch}_all_A'] = cr.get('all')
    for k in ('ca_dev_A', 'qscore', 'ma_confidence', 'ma_entropy_score'):
        row[f'mean_{k}'] = df[k].mean()
        row[f'median_{k}'] = df[k].median()
    row['n_residues_conf_lt_90'] = int((df.ma_confidence < 90).sum())
    summ.append(row)

per_res = pd.concat(per_res, ignore_index=True)
summ = pd.DataFrame(summ).round(4)
per_res.to_csv(os.path.join(wd, 'aldolase_modelbuilding_per_residue.csv'), index=False)
summ.to_csv(os.path.join(wd, 'aldolase_modelbuilding_summary.csv'), index=False)
print(summ.T.to_string())

# ---------------- plot ----------------
pickers = [p for p in ORDER if p in set(per_res.picker)]
S = summ.set_index('picker')
INK, INK2, GRID, SURF = '#0b0b0b', '#52514e', '#e6e5e0', '#fcfcfb'
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2,
                     'ytick.color': INK2, 'axes.grid': True, 'axes.grid.axis': 'y', 'grid.color': GRID,
                     'grid.linewidth': 0.6, 'axes.axisbelow': True,
                     'figure.facecolor': SURF, 'axes.facecolor': SURF})
fig = plt.figure(figsize=(12, 8))
gs = fig.add_gridspec(3, 3, height_ratios=[1.25, 1, 1], hspace=0.6, wspace=0.32)
rng = np.random.default_rng(0)
DEV_MAX = 3.0
panels = [
    ('ca_dev_A', 'Cα deviation from 6ALD (Å)',
     lambda s: f"{s.rmsd_tetramer_pruned_A:.2f} / {s.rmsd_tetramer_all_A:.2f} Å"),
    ('qscore', 'Q-score', lambda s: f"mean {s.mean_qscore:.2f}"),
    ('ma_confidence', 'ModelAngelo confidence', lambda s: f"<90: {int(s.n_residues_conf_lt_90)} res"),
]
for i, (k, lab, stat) in enumerate(panels):
    ax = fig.add_subplot(gs[0, i])
    data = [per_res.loc[per_res.picker == p, k].dropna().values for p in pickers]
    for j, (p, d) in enumerate(zip(pickers, data)):
        x = j + rng.uniform(-0.18, 0.18, len(d))
        if k == 'ca_dev_A':
            hi = d > DEV_MAX
            ax.scatter(x[~hi], d[~hi], s=4, color=COL[p], alpha=0.3, lw=0)
            if hi.any():   # off-scale values drawn as markers on the top edge
                ax.scatter(x[hi], np.full(hi.sum(), DEV_MAX), s=14, marker='^', color=COL[p],
                           lw=0, clip_on=False, zorder=3)
        else:
            ax.scatter(x, d, s=4, color=COL[p], alpha=0.3, lw=0)
    ax.boxplot(data, positions=range(len(pickers)), widths=0.5, showfliers=False,
               medianprops=dict(color=INK, lw=1.5), boxprops=dict(color=INK2),
               whiskerprops=dict(color=INK2), capprops=dict(color=INK2))
    ax.set_xticks(range(len(pickers)), [f"{p}\n{stat(S.loc[p])}" for p in pickers], fontsize=8)
    ax.set_ylabel(lab)
    if k == 'ca_dev_A':
        ax.set_ylim(0, DEV_MAX)
        ax.set_title('▲ = off-scale (> 3 Å) · tick: tetramer RMSD pruned / all', fontsize=7.5,
                     color=INK2, loc='left')

for r, (k, lab) in enumerate([('qscore', 'Q-score'), ('ma_confidence', 'Confidence')], start=1):
    ax = fig.add_subplot(gs[r, :])
    for p in pickers:
        d = per_res[(per_res.picker == p) & (per_res.chain != 'Z')].groupby('resnum')[k].mean()
        d = d.reindex(range(int(d.index.min()), int(d.index.max()) + 1))
        sm = d.rolling(5, center=True, min_periods=3).mean()
        ax.plot(sm.index, sm.values, lw=2, color=COL[p],
                label=f"{p} ({S.loc[p, 'gsfsc_resolution_A']:.2f} Å GSFSC)")
    ax.set_ylabel(f'{lab}\n(chain mean, 5-res window)')
    ax.set_xlim(0, N_SEQ + 1)
    if r == 2:
        ax.set_xlabel('Residue number (FASTA / UniProt P00883 numbering)')
    else:
        ax.legend(frameon=False, ncol=3, loc='lower center', bbox_to_anchor=(0.5, 1.0))
fig.suptitle('Aldolase ModelAngelo models: accuracy vs 6ALD, map fit and confidence', x=0.01,
             ha='left', fontsize=11, color=INK)
for ext in ('png', 'pdf'):
    fig.savefig(os.path.join(wd, f'aldolase_modelbuilding.{ext}'), dpi=200, bbox_inches='tight')
print('wrote CSVs and figure')
