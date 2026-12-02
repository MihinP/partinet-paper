# ChimeraX script: merge ModelAngelo fragments into reference chains (protein.json), then per-residue
# Calpha deviation (RMSD), Q-score and ModelAngelo confidence.
# Run: chimerax --nogui --exit --script "02_metrics.py <workdir> <picker> <model_cif> <map> <entropy_cif|none> <out_prefix>"
import sys, os, csv, json
import numpy as np
from chimerax.core.commands import run
from chimerax.geometry import align_points

wd, picker, model_cif, map_path, entropy_cif, out_prefix = sys.argv[1:7]
PROT = json.load(open(os.path.join(wd, 'protein.json')))
ref_cif = os.path.join(wd, PROT['ref_cif'])
log = session.logger.info
ASSIGN_CUTOFF = 5.0   # A, median CA distance for a fragment to count as placed on a ref chain


# ---------- mmCIF atom_site text helpers (ModelAngelo writes a single simple loop) ----------
def read_atom_site(path):
    header, cols, atoms = [], [], []
    with open(path) as fh:
        lines = fh.read().splitlines()
    i = 0
    while i < len(lines) and not lines[i].startswith('_atom_site.'):
        header.append(lines[i]); i += 1
    while i < len(lines) and lines[i].startswith('_atom_site.'):
        cols.append(lines[i].strip()); i += 1
    for ln in lines[i:]:
        if ln.startswith(('ATOM', 'HETATM')):
            atoms.append(ln.split())
    return header, cols, atoms

def col(cols, name):
    return cols.index('_atom_site.' + name)


# ---------- 1. open model and reference ----------
run(session, 'close all')
hdr, cols, atoms = read_atom_site(model_cif)
c_auth, c_label = col(cols, 'auth_asym_id'), col(cols, 'label_asym_id')
c_seq, c_lseq = col(cols, 'auth_seq_id'), col(cols, 'label_seq_id')
c_name, c_comp, c_b = col(cols, 'label_atom_id'), col(cols, 'label_comp_id'), col(cols, 'B_iso_or_equiv')
c_id = col(cols, 'id')

raw = run(session, f'open {model_cif}')[0]
ref = run(session, f'open {ref_cif}')[0]
run(session, f'delete #{ref.id_string} & (solvent | ligand | ions | ~protein)')
frag_ids = list(dict.fromkeys(a[c_auth] for a in atoms))
frag_len = {f: sum(1 for a in atoms if a[c_auth] == f and a[c_name] == 'CA') for f in frag_ids}
ref_chains = sorted(set(ref.residues.chain_ids))
log(f'METRICS {picker}: {len(frag_ids)} raw chains/fragments, lengths {frag_len}; ref chains {ref_chains}')

# ---------- 2. assign fragments to reference chains ----------
longest = max(frag_len, key=frag_len.get)
run(session, f'matchmaker #{ref.id_string} to #{raw.id_string}/{longest}')  # moves reference only
ref_ca = {ch: ref.atoms[(ref.atoms.names == 'CA') & (ref.atoms.residues.chain_ids == ch)].scene_coords
          for ch in ref_chains}
assign, frag_dist = {}, {}
for f in frag_ids:
    ca = raw.atoms[(raw.atoms.names == 'CA') & (raw.atoms.residues.chain_ids == f)].scene_coords
    if len(ca) == 0:
        continue
    best = None
    for ch, rc in ref_ca.items():
        d = np.sqrt(((ca[:, None, :] - rc[None, :, :]) ** 2).sum(-1)).min(1)
        md = float(np.median(d))
        if best is None or md < best[1]:
            best = (ch, md)
    frag_dist[f] = best[1]
    if best[1] <= ASSIGN_CUTOFF:
        assign[f] = best[0]
    else:
        log(f'METRICS WARNING {picker}: fragment {f} ({frag_len[f]} res) median dist {best[1]:.1f} A '
            f'to nearest ref chain {best[0]} -> left unassigned (chain Z)')
        assign[f] = 'Z'
log(f'METRICS {picker}: fragment -> chain {assign}  median dists { {k: round(v, 2) for k, v in frag_dist.items()} }')

# per (new chain, resnum): keep the fragment whose CA has the highest confidence
ca_b = {}
for a in atoms:
    if a[c_name] == 'CA':
        ca_b[(a[c_auth], a[c_seq])] = float(a[c_b])
owner = {}
n_dupe = 0
for (f, rn), b in ca_b.items():
    key = (assign[f], rn)
    if key in owner:
        n_dupe += 1
        if b > ca_b[(owner[key], rn)]:
            owner[key] = f
    else:
        owner[key] = f
if n_dupe:
    log(f'METRICS {picker}: {n_dupe} residue-number clashes between fragments resolved by confidence')

merged_cif = f'{out_prefix}_merged.cif'
with open(merged_cif, 'w') as fh:
    fh.write('\n'.join(hdr + cols) + '\n')
    # keep the winning fragment per (chain, residue); write sorted by chain then residue number
    # (fragments in file order give non-monotonic numbering, which crashes ChimeraX bond inference)
    kept = []
    for i, a in enumerate(atoms):
        f = a[c_auth]
        newc = assign[f]
        if owner.get((newc, a[c_seq])) != f:
            continue
        kept.append((newc, int(a[c_seq]), i, a))
    kept.sort(key=lambda t: (t[0], t[1], t[2]))
    for n, (newc, _, _, a) in enumerate(kept, start=1):
        a = list(a)
        a[c_id] = str(n); a[c_auth] = newc; a[c_label] = newc
        fh.write(' '.join(a) + '\n')
    fh.write('#\n')

# ---------- 3. reopen merged model + map; Q-score first (model stays in map frame) ----------
run(session, f'close #{raw.id_string}')
mdl = run(session, f'open {merged_cif}')[0]
vol = run(session, f'open {map_path}')[0]
def q_scores(atoms, vol, sigma=0.6, n_pts=8, rmax=2.0, step=0.1, n_cand=64, seed=0):
    """Pintilie et al. 2020 Q-score (mapq defaults). Returns per-atom Q."""
    from scipy.spatial import cKDTree
    xyz = atoms.scene_coords.astype(np.float64)
    na = len(xyz)
    tree = cKDTree(xyz)
    m = vol.full_matrix()
    avg, sd = float(m.mean()), float(m.std())
    A, B = avg + 10 * sd, avg - sd
    # Fibonacci sphere candidates
    k = np.arange(n_cand) + 0.5
    phi = np.arccos(1 - 2 * k / n_cand); th = np.pi * (1 + 5 ** 0.5) * k
    sph = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)
    rng = np.random.default_rng(seed)
    radii = np.round(np.arange(0, rmax + 1e-6, step), 3)
    U = np.full((na, len(radii), n_pts), np.nan); V = np.full_like(U, np.nan)
    for ri, r in enumerate(radii):
        g = A * np.exp(-0.5 * (r / sigma) ** 2) + B
        if r == 0:
            vals = vol.interpolated_values(xyz.astype(np.float32))
            U[:, ri, :] = vals[:, None]; V[:, ri, :] = g
            continue
        # random rotation of candidate set per shell (shared by all atoms)
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        pts = xyz[:, None, :] + r * (sph @ q.T)[None, :, :]          # na x n_cand x 3
        _, nn = tree.query(pts.reshape(-1, 3))
        ok = (nn.reshape(na, n_cand) == np.arange(na)[:, None])
        # first n_pts valid candidates per atom
        order = np.argsort(~ok, axis=1, kind='stable')[:, :n_pts]
        valid = np.take_along_axis(ok, order, 1)
        sel = np.take_along_axis(pts, order[:, :, None], 1)
        vals = vol.interpolated_values(sel.reshape(-1, 3).astype(np.float32)).reshape(na, n_pts)
        U[:, ri, :] = np.where(valid, vals, np.nan); V[:, ri, :] = np.where(valid, g, np.nan)
    U = U.reshape(na, -1); V = V.reshape(na, -1)
    Uc = U - np.nanmean(U, 1, keepdims=True); Vc = V - np.nanmean(V, 1, keepdims=True)
    num = np.nansum(Uc * Vc, 1)
    den = np.sqrt(np.nansum(Uc ** 2, 1) * np.nansum(Vc ** 2, 1))
    return num / den

qa = q_scores(mdl.atoms, vol)
qres = {}
for key, q in zip(zip(mdl.atoms.residues.chain_ids, mdl.atoms.residues.numbers), qa):
    qres.setdefault((key[0], int(key[1])), []).append(q)
qres = {k: float(np.nanmean(v)) for k, v in qres.items()}
log(f'METRICS {picker}: Q-score for {len(qres)} residues, mean {np.mean(list(qres.values())):.3f}, '
    f'map mean {float(vol.full_matrix().mean()):.4g} sd {float(vol.full_matrix().std()):.4g}')

# ---------- 4/5. Calpha RMSD with residues paired by sequence register ----------
# ModelAngelo numbers residues by FASTA position, so pairs are made by residue number
# (plus a per-chain constant offset to reference numbering, found by maximising matches).
# This avoids gapped sequence alignments pairing residues across chain breaks.
# Superposition uses matchmaker-style iterative pruning (2 A cutoff, drop worst 10%/iteration);
# 'pruned' = RMSD of the retained pairs, 'all' = RMSD of every pair under that same superposition
# (the same convention as matchmaker's "across all N pairs").
def fit_prune(X, Y, cutoff=2.0):
    keep = np.ones(len(X), bool)
    while True:
        tf, rms = align_points(X[keep], Y[keep])
        d = np.linalg.norm(tf.transform_points(X) - Y, axis=1)
        if not (keep & (d > cutoff)).any():
            break
        idx = np.where(keep)[0]
        worst = idx[np.argsort(-d[idx])][:max(1, int(0.1 * len(idx)))]
        keep[worst[d[worst] > cutoff]] = False
    return float(rms), float(np.sqrt((d ** 2).mean())), keep, d

def ca_by_num(struct, ch, scene):
    a = struct.atoms[(struct.atoms.names == 'CA') & (struct.atoms.residues.chain_ids == ch)]
    xyz = a.scene_coords if scene else a.coords   # ref: local coords (one frame, unaffected by moves)
    return {int(n): (x, rn) for n, x, rn in zip(a.residues.numbers, xyz, a.residues.names)}

dev, chain_rmsd, register = {}, {}, {}
pairs_m, pairs_r, pair_keys = [], [], []
for ch in sorted(set(mdl.residues.chain_ids)):
    if ch not in ref_chains:
        continue
    M, R = ca_by_num(mdl, ch, True), ca_by_num(ref, ch, False)
    def score(off):
        return sum(1 for n, (_, rn) in M.items() if n + off in R and R[n + off][1] == rn)
    off = max(range(-10, 11), key=score)
    keys = [n for n in sorted(M) if n + off in R]
    ident = score(off) / max(1, len(keys))
    register[ch] = dict(offset=off, n_paired=len(keys), name_identity=round(ident, 4))
    X = np.array([M[n][0] for n in keys]); Y = np.array([R[n + off][0] for n in keys])
    rms_p, rms_a, keep, d = fit_prune(X, Y)
    for n, dd, k in zip(keys, d, keep):
        dev[(ch, n)] = (float(dd), bool(k))
    chain_rmsd[ch] = dict(pruned=rms_p, all=rms_a, n_pruned=int(keep.sum()), n_all=len(keys))
    pairs_m.append(X); pairs_r.append(Y); pair_keys += [(ch, n) for n in keys]
    log(f'METRICS {picker} chain {ch}: offset {off:+d} identity {ident:.3f}; RMSD pruned {rms_p:.3f} '
        f'({keep.sum()}) all {rms_a:.3f} ({len(keys)})')

X = np.concatenate(pairs_m); Y = np.concatenate(pairs_r)
rms_p, rms_a, keep, d = fit_prune(X, Y)
cplx = dict(all=rms_a, pruned=rms_p, n_all=int(len(X)), n_pruned=int(keep.sum()))
cplx_dev = {k: float(v) for k, v in zip(pair_keys, d)}
log(f'METRICS {picker} complex: RMSD pruned {rms_p:.3f} ({keep.sum()}) all {rms_a:.3f} ({len(X)})')

# ---------- 5b. sequence-numbering (register) errors at chain gaps ----------
# A junction between consecutive built residues i<j is flagged when the CA geometry contradicts
# the numbering: bonded (CA-CA < 4.2 A) but numbers skip residues, or consecutive numbers not bonded.
# Both residues at a flagged junction get register_flag=True. Applied identically to every picker.
reg_flag, junctions = set(), []
for ch in sorted(set(mdl.residues.chain_ids)):
    a = mdl.atoms[(mdl.atoms.names == 'CA') & (mdl.atoms.residues.chain_ids == ch)]
    nums = np.array(a.residues.numbers); xyz = a.scene_coords
    o = np.argsort(nums); nums, xyz = nums[o], xyz[o]
    dist = np.linalg.norm(xyz[1:] - xyz[:-1], axis=1); gap = nums[1:] - nums[:-1]
    bad = ((gap > 1) & (dist < 4.2)) | ((gap == 1) & (dist > 4.2))
    for i in np.where(bad)[0]:
        junctions.append((ch, int(nums[i]), int(nums[i + 1]), int(gap[i]), round(float(dist[i]), 2)))
        reg_flag.add((ch, int(nums[i]))); reg_flag.add((ch, int(nums[i + 1])))
# misregistered stretches: placed in density but numbered for a different part of the sequence.
# Checked per ModelAngelo fragment AND per bonded stretch (consecutive built CA < 4.2 A apart),
# so a short misnumbered stretch inside an otherwise-correct fragment is caught too.
# A group is flagged when its median CA deviation from its numbered reference positions > 3 A.
groups = {}
for (ch, n), (dd, _) in dev.items():
    groups.setdefault(('fragment', owner.get((ch, str(n)))), []).append(((ch, n), dd))
for ch in sorted(set(mdl.residues.chain_ids)):
    a = mdl.atoms[(mdl.atoms.names == 'CA') & (mdl.atoms.residues.chain_ids == ch)]
    nums = np.array(a.residues.numbers); xyz = a.scene_coords
    o = np.argsort(nums); nums, xyz = nums[o], xyz[o]
    seg = np.concatenate([[0], np.cumsum(np.linalg.norm(xyz[1:] - xyz[:-1], axis=1) > 4.2)])
    for n, sg in zip(nums, seg):
        if (ch, int(n)) in dev:
            groups.setdefault(('stretch', f'{ch}{int(sg)}'), []).append(((ch, int(n)), dev[(ch, int(n))][0]))
misreg = {}
for (kind, gid), lst in groups.items():
    med = float(np.median([dd for _, dd in lst]))
    if med > 3.0:
        ks = [k for k, _ in lst]
        misreg[f'{kind}:{gid}'] = dict(n_res=len(lst), median_dev_A=round(med, 2), chain=ks[0][0],
                                       resnums=[min(k[1] for k in ks), max(k[1] for k in ks)])
        reg_flag.update(ks)
if misreg:
    log(f'METRICS {picker}: misregistered groups {misreg}')
dv = np.array([v for k, v in cplx_dev.items() if k not in reg_flag])
cplx['all_excl_register'] = float(np.sqrt((dv ** 2).mean()))
cplx['n_excl_register'] = int(len(dv))
log(f'METRICS {picker}: {len(junctions)} register-error junctions, {len(reg_flag)} residues flagged; '
    f'complex RMSD all excl. flagged {cplx["all_excl_register"]:.3f} ({len(dv)})')

# ---------- 6. confidence (ModelAngelo B-factor column) and entropy score ----------
ent = {}
if entropy_cif != 'none' and os.path.exists(entropy_cif):
    _, ecols, eatoms = read_atom_site(entropy_cif)
    for a in eatoms:
        if a[col(ecols, 'label_atom_id')] == 'CA':
            ent[(a[col(ecols, 'auth_asym_id')], a[col(ecols, 'auth_seq_id')])] = float(a[col(ecols, 'B_iso_or_equiv')])

rows = []
for r in mdl.residues:
    ca = r.find_atom('CA')
    if ca is None:
        continue
    key = (r.chain_id, r.number)
    f = owner.get((r.chain_id, str(r.number)))
    dv = dev.get(key, (None, None))
    rows.append(dict(picker=picker, chain=r.chain_id, resnum=r.number, resname=r.name,
                     fragment_origin=f, ca_dev_A=dv[0], in_pruned_set=dv[1],
                     ca_dev_complex_fit_A=cplx_dev.get(key),
                     register_flag=key in reg_flag,
                     qscore=qres.get(key), ma_confidence=float(ca.bfactor),
                     ma_entropy_score=ent.get((f, str(r.number)))))
with open(f'{out_prefix}_per_residue.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

summary = dict(picker=picker, model=model_cif, map=map_path, n_raw_fragments=len(frag_ids),
               raw_fragment_lengths=frag_len, fragment_assignment=assign,
               fragment_median_dist=frag_dist, n_residue_clashes=n_dupe,
               n_residues_merged=len(rows), chain_register=register, chain_rmsd=chain_rmsd, complex_rmsd=cplx,
               n_register_junctions=len(junctions), register_junctions=junctions,
               misregistered_fragments=misreg)
with open(f'{out_prefix}_summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1)
log(f'METRICS DONE {picker}')
