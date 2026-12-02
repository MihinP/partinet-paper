# ChimeraX script: fetch reference (protein.json), decide map handedness by global fit, write hand-corrected maps.
# Run: chimerax --nogui --exit --script "00_hand_check.py <workdir> [n_search] [picker ...]"
import sys, os, csv, json
from chimerax.core.commands import run

wd = sys.argv[1]
n_search = int(sys.argv[2]) if len(sys.argv) > 2 else 100
only = set(sys.argv[3:])
MIN_CORR = 0.3   # best-hand fit must exceed this, else the search did not converge
P = json.load(open(os.path.join(wd, 'protein.json')))
ref = os.path.join(wd, P['ref_cif'])
maps_dir = os.path.join(wd, 'maps')


if not os.path.exists(ref):
    run(session, P['fetch_cmd'])
    run(session, f'save {ref} models #1')
    run(session, 'close all')

rows = []
with open(os.path.join(wd, 'config.tsv')) as fh:
    cfg = list(csv.DictReader(fh, delimiter='\t'))

for c in cfg:
    picker = c['picker']
    if only and picker not in only:
        continue
    run(session, 'close all')
    m_orig = run(session, f'open {c["map_sharp"]}')[0]             # #1
    m_flip = run(session, f'volume flip #{m_orig.id_string}')     # #2
    m_flip = m_flip if not isinstance(m_flip, list) else m_flip[0]
    res = {}
    for label, vol in (('original', m_orig), ('flipped', m_flip)):
        # binned copy for a fast global search
        b = run(session, f'volume bin #{vol.id_string} binSize 2')
        b = b if not isinstance(b, list) else b[0]
        run(session, f'volume #{b.id_string} encloseVolume {P["enclose_volume_A3"]}')
        s = run(session, f'open {ref}')[0]
        fits = run(session, f'fitmap #{s.id_string} inMap #{b.id_string} resolution {P["fit_resolution_A"]} '
                            f'search {n_search} placement sr clusterAngle 6 listFits false')
        best = max([f.correlation() for f in (fits or [])], default=float('nan'))
        res[label] = best
        session.logger.info(f'HANDCHECK {picker} {label} corr={best:.4f}')
        run(session, f'close #{s.id_string},{b.id_string}')
    if any(v != v for v in res.values()):
        raise RuntimeError(f'hand check failed for {picker}: {res}')
    if max(res.values()) < MIN_CORR:
        raise RuntimeError(f'hand check did not converge for {picker}: {res}')
    hand = 'flipped' if res['flipped'] > res['original'] else 'original'
    out = os.path.join(maps_dir, f'{picker}.mrc')
    keep = m_flip if hand == 'flipped' else m_orig
    run(session, f'save {out} models #{keep.id_string}')
    rows.append([picker, c['cs_job'], c['map_sharp'], f"{res['original']:.4f}",
                 f"{res['flipped']:.4f}", hand, out])

# merge with any existing rows (re-runs of a subset update only those pickers)
tsv = os.path.join(maps_dir, 'hand_check.tsv')
hdr = ['picker', 'cs_job', 'source_map', 'corr_original', 'corr_flipped', 'chosen_hand', 'map_used', 'n_search']
old = {}
if os.path.exists(tsv):
    with open(tsv) as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            old[r['picker']] = [r.get(h, '') for h in hdr]
for r in rows:
    old[r[0]] = r + [str(n_search)]
with open(tsv, 'w') as fh:
    w = csv.writer(fh, delimiter='\t')
    w.writerow(hdr)
    w.writerows(old[c['picker']] for c in cfg if c['picker'] in old)
