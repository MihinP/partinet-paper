#!/usr/bin/env python3
"""Map-map and map-model correlations for the picker reconstructions.

The deposited EMD and PDB stay fixed. Each filtered refine map is rigid-fit
into that frame, once per hand, and both scores use the winning pose.
"""

from __future__ import annotations

import csv
import json
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import gemmi
import numpy as np
from scipy import ndimage
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
PROJECT = Path("/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison")
REFS = ROOT / "references"
OUT_DIR = ROOT / "correlations"
CSV_PATH = ROOT / "correlations.csv"
JOBS_CSV = ROOT / "existing_job_reference.csv"

COMPARE_A = 15.0
# floor15: max(15 Å, GS-FSC). gsfsc: low-pass reference and reconstruction to the GS-FSC.
CUTOFF_MODE = "floor15"
MODEL_FIT_A = 5.0
SEARCH_STEP_DEG = 12.0
SEARCH_N = 36
N_WORKERS = min(8, int(os.environ.get("SLURM_CPUS_PER_TASK") or os.cpu_count() or 1))
HAND_MARGIN = 0.05
FRAME_CC_MIN = 0.5
TOP_REFINE = 4


@dataclass
class Volume:
    data: np.ndarray  # [x, y, z]
    apix: np.ndarray  # (3,)
    origin: np.ndarray  # world Å of index (0, 0, 0)


def load_volume(path: Path) -> Volume:
    m = gemmi.read_ccp4_map(str(path))
    m.setup(0.0)
    grid = m.grid
    data = np.array(grid.array, dtype=np.float32, copy=True)
    apix = np.array(grid.spacing, dtype=np.float64)
    o = grid.get_position(0, 0, 0)
    origin = np.array([o.x, o.y, o.z], dtype=np.float64)
    return Volume(data, apix, origin)


def write_volume(path: Path, data: np.ndarray, ref: Volume) -> None:
    """Write data on the same grid as ref. Array is [x, y, z]."""
    arr = np.ascontiguousarray(np.transpose(data, (2, 1, 0)), dtype=np.float32)
    import mrcfile

    path.parent.mkdir(parents=True, exist_ok=True)
    with mrcfile.new(str(path), overwrite=True) as mrc:
        mrc.set_data(arr)
        mrc.voxel_size = (
            float(ref.apix[0]),
            float(ref.apix[1]),
            float(ref.apix[2]),
        )
        mrc.header.origin.x = float(ref.origin[0])
        mrc.header.origin.y = float(ref.origin[1])
        mrc.header.origin.z = float(ref.origin[2])
        mrc.header.nxstart = 0
        mrc.header.nystart = 0
        mrc.header.nzstart = 0
        mrc.update_header_stats()


def lowpass(data: np.ndarray, apix: float, cutoff_A: float) -> np.ndarray:
    spec = np.fft.rfftn(data, axes=(0, 1, 2))
    fx = np.fft.fftfreq(data.shape[0], d=apix)
    fy = np.fft.fftfreq(data.shape[1], d=apix)
    fz = np.fft.rfftfreq(data.shape[2], d=apix)
    rad = np.sqrt(
        fx[:, None, None] ** 2 + fy[None, :, None] ** 2 + fz[None, None, :] ** 2
    )
    f_cut = 1.0 / cutoff_A
    f0 = 0.85 * f_cut
    filt = np.ones(rad.shape, dtype=np.float32)
    mid = (rad > f0) & (rad < f_cut)
    filt[mid] = 0.5 * (1.0 + np.cos(np.pi * (rad[mid] - f0) / (f_cut - f0)))
    filt[rad >= f_cut] = 0.0
    out = np.fft.irfftn(spec * filt, s=data.shape, axes=(0, 1, 2))
    return out.astype(np.float32)


def lowpass_volume(vol: Volume, cutoff_A: float) -> Volume:
    apix = float(np.mean(vol.apix))
    return Volume(lowpass(vol.data, apix, cutoff_A), vol.apix.copy(), vol.origin.copy())


def center_of_mass(vol: Volume) -> np.ndarray:
    data = vol.data
    w = np.clip(data, 0.0, None).astype(np.float64)
    if w.sum() <= 0:
        w = np.ones(data.shape, dtype=np.float64)
    thr = np.percentile(data, 90)
    w[data < thr] = 0.0
    if w.sum() <= 0:
        w = np.clip(data, 0.0, None).astype(np.float64)
    idx = np.indices(data.shape, dtype=np.float64)
    com_idx = np.array([(idx[i] * w).sum() / w.sum() for i in range(3)])
    return vol.origin + com_idx * vol.apix


def molecular_radius(vol: Volume, com: np.ndarray) -> float:
    data = vol.data
    thr = np.percentile(data, 92)
    sel = np.argwhere(data > thr)
    if len(sel) < 10:
        sel = np.argwhere(data > np.percentile(data, 80))
    if len(sel) == 0:
        return 0.5 * float(np.max(np.array(data.shape) * vol.apix))
    pts = vol.origin + sel.astype(np.float64) * vol.apix
    dist = np.linalg.norm(pts - com, axis=1)
    return float(np.percentile(dist, 99))


def sample_at_world(vol: Volume, world: np.ndarray) -> np.ndarray:
    """world is (3, ...) in Å. Returns sampled values."""
    ijk = (world - vol.origin[:, None]) / vol.apix[:, None]
    shape = world.shape[1:]
    coords = ijk.reshape(3, -1)
    vals = ndimage.map_coordinates(vol.data, coords, order=1, mode="constant", cval=0.0)
    return vals.reshape(shape).astype(np.float32)


def resample_centered(vol: Volume, com: np.ndarray, apix: float, n: int) -> np.ndarray:
    origin = com - apix * (n - 1) / 2.0
    xs = origin[0] + np.arange(n) * apix
    ys = origin[1] + np.arange(n) * apix
    zs = origin[2] + np.arange(n) * apix
    out = np.empty((n, n, n), dtype=np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    for ix, x in enumerate(xs):
        world = np.stack(
            [np.full(yy.shape, x, dtype=np.float64), yy, zz],
            axis=0,
        ).reshape(3, -1)
        out[ix] = sample_at_world(vol, world).reshape(yy.shape)
    return out


def weighted_cc(a: np.ndarray, b: np.ndarray, w: np.ndarray) -> float:
    w = w.astype(np.float64)
    sw = float(w.sum())
    if sw <= 0:
        return float("nan")
    aa = a.astype(np.float64)
    bb = b.astype(np.float64)
    ma = float((w * aa).sum() / sw)
    mb = float((w * bb).sum() / sw)
    da = aa - ma
    db = bb - mb
    num = float((w * da * db).sum())
    den = np.sqrt(float((w * da * da).sum()) * float((w * db * db).sum()))
    if den <= 0:
        return float("nan")
    return num / den


def make_mask(vol: Volume, dilate_A: float = 8.0, edge_A: float = 6.0) -> np.ndarray:
    data = vol.data
    solvent = float(np.median(data))
    hi = float(np.percentile(data, 99.5))
    level = solvent + 0.15 * (hi - solvent)
    binary = data > level
    apix = float(np.mean(vol.apix))
    dist_out = ndimage.distance_transform_edt(~binary)
    near = dist_out <= (dilate_A / apix)
    dist = ndimage.distance_transform_edt(~near)
    edge = max(edge_A / apix, 1e-6)
    phase = np.clip(dist / edge, 0.0, 1.0)
    mask = np.where(dist <= 0, 1.0, 0.5 * (1.0 + np.cos(np.pi * phase))).astype(np.float32)
    mask[dist >= edge] = 0.0
    return mask


_ROTATION_CACHE: dict[float, np.ndarray] = {}


def rotation_grid(step_deg: float) -> np.ndarray:
    cached = _ROTATION_CACHE.get(step_deg)
    if cached is not None:
        return cached
    step = np.deg2rad(step_deg)
    betas = np.arange(step / 2.0, np.pi, step)
    n_gamma = max(1, int(round(2.0 * np.pi / step)))
    gammas = np.linspace(0.0, 2.0 * np.pi, n_gamma, endpoint=False)
    mats = []
    for beta in betas:
        n_alpha = max(1, int(round(max(np.sin(beta), 0.0) * 2.0 * np.pi / step)))
        alphas = np.linspace(0.0, 2.0 * np.pi, n_alpha, endpoint=False)
        for alpha in alphas:
            angs = np.column_stack(
                [
                    np.full(len(gammas), np.rad2deg(alpha)),
                    np.full(len(gammas), np.rad2deg(beta)),
                    np.rad2deg(gammas),
                ]
            )
            mats.append(Rotation.from_euler("ZYZ", angs, degrees=True).as_matrix())
    grid = np.concatenate(mats, axis=0).astype(np.float64)
    _ROTATION_CACHE[step_deg] = grid
    return grid


def _flatten(vol: np.ndarray) -> np.ndarray:
    level = np.percentile(vol, 88)
    out = np.maximum(vol - level, 0).astype(np.float32)
    out -= out.mean()
    return out


def _rotate_about(vol: np.ndarray, linear: np.ndarray, center: np.ndarray) -> np.ndarray:
    # output(center + v) = input(center + inv(linear) @ v)
    inv = np.linalg.inv(linear)
    offset = center - inv @ center
    return ndimage.affine_transform(
        vol, inv, offset=offset, order=1, mode="constant", cval=0.0
    ).astype(np.float32)


def _fft_shift(ref_fft: np.ndarray, ref_norm: float, mov: np.ndarray, shape: tuple[int, int, int]):
    mov = mov.astype(np.float32, copy=False)
    mov_norm = float(np.linalg.norm(mov))
    if mov_norm < 1e-8 or ref_norm < 1e-8:
        return -1.0, np.zeros(3, dtype=np.int32)
    mf = np.fft.rfftn(mov, axes=(0, 1, 2))
    cc = np.fft.irfftn(ref_fft * np.conj(mf), s=shape, axes=(0, 1, 2))
    flat = int(np.argmax(cc))
    idx = np.unravel_index(flat, shape)
    shift = np.empty(3, dtype=np.float64)
    for axis, (at, n) in enumerate(zip(idx, shape)):
        prev_i = (at - 1) % n
        next_i = (at + 1) % n
        neighbor = list(idx)
        neighbor[axis] = prev_i
        ym = float(cc[tuple(neighbor)])
        neighbor[axis] = next_i
        yp = float(cc[tuple(neighbor)])
        y0 = float(cc[idx])
        denom = ym - 2.0 * y0 + yp
        delta = 0.5 * (ym - yp) / denom if abs(denom) > 1e-12 else 0.0
        delta = float(np.clip(delta, -0.5, 0.5))
        raw = at + delta
        shift[axis] = raw if raw <= n / 2.0 else raw - n
    peak = float(cc[idx]) / (ref_norm * mov_norm)
    return peak, shift


def _score_chunk(payload):
    mov, mats, mirror, ref_fft, ref_norm, center, shape = payload
    mirror_m = np.diag([-1.0, 1.0, 1.0]) if mirror else np.eye(3)
    scored = []
    for mat in mats:
        linear = mat @ mirror_m
        rotated = _rotate_about(mov, linear, center)
        peak, shift = _fft_shift(ref_fft, ref_norm, rotated, shape)
        scored.append((peak, mat, shift))
    scored.sort(key=lambda item: item[0], reverse=True)
    top = scored[:3]
    return [(s, m.tolist(), sh.tolist()) for s, m, sh in top]


def _prepare_search(ref: Volume, mov: Volume, cutoff_A: float):
    ref_l = lowpass_volume(ref, cutoff_A)
    mov_l = lowpass_volume(mov, cutoff_A)
    c_ref = center_of_mass(ref_l)
    c_mov = center_of_mass(mov_l)
    radius = max(molecular_radius(ref_l, c_ref), molecular_radius(mov_l, c_mov)) + 12.0
    side = 2.0 * radius
    apix = max(4.0, side / SEARCH_N)
    n = int(np.ceil(side / apix))
    if n % 2 == 0:
        n += 1
    n = int(np.clip(n, 17, SEARCH_N if side / SEARCH_N >= 4.0 else n))
    # Keep the cube small. Coarser than 4 Å/pix is fine because both maps are low-passed.
    if n > SEARCH_N:
        n = SEARCH_N if SEARCH_N % 2 else SEARCH_N + 1
        apix = side / n
    ref_c = _flatten(resample_centered(ref_l, c_ref, apix, n))
    mov_c = _flatten(resample_centered(mov_l, c_mov, apix, n))
    return ref_c, mov_c, c_ref, c_mov, apix


def _refine_pose(ref_c, mov_c, ref_fft, ref_norm, center, mat0, mirror, shift0):
    mirror_m = np.diag([-1.0, 1.0, 1.0]) if mirror else np.eye(3)
    shape = ref_c.shape

    def eval_rotvec(rotvec):
        dR = Rotation.from_rotvec(rotvec).as_matrix()
        mat = dR @ mat0
        rotated = _rotate_about(mov_c, mat @ mirror_m, center)
        peak, shift = _fft_shift(ref_fft, ref_norm, rotated, shape)
        return -peak, shift, mat

    result = minimize(
        lambda w: eval_rotvec(w)[0],
        np.zeros(3),
        method="Nelder-Mead",
        options={"maxiter": 40, "xatol": 0.02, "fatol": 1e-3},
    )
    peak_neg, shift, mat = eval_rotvec(result.x)
    if -peak_neg < _fft_shift(
        ref_fft,
        ref_norm,
        _rotate_about(mov_c, mat0 @ mirror_m, center),
        shape,
    )[0]:
        return mat0, shift0, -eval_rotvec(np.zeros(3))[0]
    return mat, shift, -peak_neg


def global_fit(ref: Volume, mov: Volume, cutoff_A: float, hands: tuple[bool, ...]):
    """Return the best pose for each hand.

    Pose moves a point x of `mov` to y = R @ M @ (x - c) + c + t,
    with c the moving center of mass and M a mirror through x when requested.
    """
    ref_c, mov_c, c_ref, c_mov, apix = _prepare_search(ref, mov, cutoff_A)
    ref_fft = np.fft.rfftn(ref_c, axes=(0, 1, 2))
    ref_norm = float(np.linalg.norm(ref_c))
    center = np.full(3, (ref_c.shape[0] - 1) / 2.0)
    mats = rotation_grid(SEARCH_STEP_DEG)
    poses = {}
    chunks = np.array_split(mats, max(1, min(N_WORKERS, len(mats))))
    for mirror in hands:
        payloads = [
            (mov_c, chunk, mirror, ref_fft, ref_norm, center, ref_c.shape)
            for chunk in chunks
            if len(chunk)
        ]
        tops = []
        if N_WORKERS > 1 and len(payloads) > 1:
            with ProcessPoolExecutor(max_workers=N_WORKERS) as pool:
                for part in pool.map(_score_chunk, payloads):
                    tops.extend(part)
        else:
            for payload in payloads:
                tops.extend(_score_chunk(payload))
        tops.sort(key=lambda item: item[0], reverse=True)
        best_score = -np.inf
        best = None
        for score, mat_list, shift_list in tops[:TOP_REFINE]:
            mat = np.array(mat_list, dtype=np.float64)
            shift = np.array(shift_list, dtype=np.float64)
            mat_r, shift_r, score_r = _refine_pose(
                ref_c, mov_c, ref_fft, ref_norm, center, mat, mirror, shift
            )
            if score_r > best_score:
                best_score = score_r
                best = (mat_r, shift_r, score_r)
        mat, shift, score = best
        t_res = shift.astype(np.float64) * apix
        t = c_ref - c_mov + t_res
        poses[mirror] = {
            "R": mat,
            "t": t,
            "com": c_mov,
            "search_cc": float(score),
            "mirror": mirror,
        }
    return poses


def local_refine(ref: Volume, mov: Volume, pose: dict, mask: np.ndarray, cutoff_A: float) -> dict:
    """Coarse-to-fine rigid refinement of pose by masked CC, ending at cutoff_A.

    The global search is only good to a few degrees, which is too coarse to
    score detail finer than ~10 Å.
    """
    stages = [c for c in (12.0, 8.0) if c > cutoff_A] + [cutoff_A]
    ref_apix = float(np.mean(ref.apix))
    for stage in stages:
        ref_lp = lowpass_volume(ref, stage)
        mov_lp = lowpass_volume(mov, stage)
        stride = max(1, int(round((stage / 3.0) / ref_apix)))
        sub = mask[::stride, ::stride, ::stride]
        idx = np.argwhere(sub > 0.05) * stride
        weights = mask[idx[:, 0], idx[:, 1], idx[:, 2]].astype(np.float64)
        ref_vals = ref_lp.data[idx[:, 0], idx[:, 1], idx[:, 2]].astype(np.float64)
        dest = (ref.origin[:, None] + idx.T.astype(np.float64) * ref.apix[:, None])
        rot0 = pose["R"]
        t0 = pose["t"]

        def neg_cc(x):
            rot = Rotation.from_rotvec(x[:3] * 0.02).as_matrix() @ rot0
            src = source_world(dest, rot, t0 + x[3:], pose["com"], pose["mirror"])
            vals = sample_at_world(mov_lp, src).astype(np.float64)
            return -weighted_cc(ref_vals, vals, weights)

        result = minimize(
            neg_cc,
            np.zeros(6),
            method="Powell",
            options={"maxiter": 3000, "xtol": 1e-2, "ftol": 1e-5},
        )
        x = result.x
        pose = dict(pose)
        pose["R"] = Rotation.from_rotvec(x[:3] * 0.02).as_matrix() @ rot0
        pose["t"] = t0 + x[3:]
        pose["refined_cc"] = float(-result.fun)
    return pose


def apply_point_transform(points: np.ndarray, rot: np.ndarray, trans: np.ndarray, com: np.ndarray, mirror: bool):
    mirror_m = np.diag([-1.0, 1.0, 1.0]) if mirror else np.eye(3)
    local = points - com
    local = local @ mirror_m.T
    local = local @ rot.T
    return local + com + trans


def source_world(dest_world: np.ndarray, rot: np.ndarray, trans: np.ndarray, com: np.ndarray, mirror: bool):
    """Map destination world points (3, N) to source world points."""
    mirror_m = np.diag([-1.0, 1.0, 1.0]) if mirror else np.eye(3)
    # x = c + M @ R.T @ (p - c - t)
    linear = mirror_m @ rot.T
    delta = dest_world - (com + trans)[:, None]
    return com[:, None] + linear @ delta


def resample_pose(mov: Volume, ref: Volume, pose: dict) -> np.ndarray:
    nx, ny, nz = ref.data.shape
    xs = ref.origin[0] + np.arange(nx) * ref.apix[0]
    ys = ref.origin[1] + np.arange(ny) * ref.apix[1]
    zs = ref.origin[2] + np.arange(nz) * ref.apix[2]
    out = np.empty((nx, ny, nz), dtype=np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    for ix, x in enumerate(xs):
        dest = np.stack(
            [np.full(yy.shape, x, dtype=np.float64), yy, zz],
            axis=0,
        ).reshape(3, -1)
        src = source_world(dest, pose["R"], pose["t"], pose["com"], pose["mirror"])
        out[ix] = sample_at_world(mov, src).reshape(yy.shape)
    return out


def molmap(coords: np.ndarray, template: Volume, resolution: float) -> np.ndarray:
    hist = np.zeros(template.data.shape, dtype=np.float32)
    ijk = (coords - template.origin) / template.apix
    idx = np.rint(ijk).astype(np.int32)
    shape = np.array(template.data.shape)
    ok = np.all((idx >= 0) & (idx < shape), axis=1)
    idx = idx[ok]
    if len(idx) == 0:
        return hist
    np.add.at(hist, (idx[:, 0], idx[:, 1], idx[:, 2]), 1.0)
    sigma = 0.225 * resolution / float(np.mean(template.apix))
    sigma = max(sigma, 0.5)
    return ndimage.gaussian_filter(hist, sigma, mode="constant").astype(np.float32)


def atom_coords(structure: gemmi.Structure) -> np.ndarray:
    pts = []
    for cra in structure[0].all():
        if cra.atom.element.name == "H":
            continue
        if cra.atom.has_altloc() and cra.atom.altloc != "A":
            continue
        pos = cra.atom.pos
        pts.append((pos.x, pos.y, pos.z))
    return np.asarray(pts, dtype=np.float64)


def load_model(path: Path) -> gemmi.Structure:
    st = gemmi.read_structure(str(path))
    st.remove_hydrogens()
    st.remove_alternative_conformations()
    return st


def set_atom_coords(structure: gemmi.Structure, coords: np.ndarray) -> None:
    i = 0
    for cra in structure[0].all():
        if cra.atom.element.name == "H":
            continue
        if cra.atom.has_altloc() and cra.atom.altloc != "A":
            continue
        x, y, z = coords[i]
        cra.atom.pos = gemmi.Position(float(x), float(y), float(z))
        i += 1
    if i != len(coords):
        raise RuntimeError(f"atom count changed while writing coordinates ({i} vs {len(coords)})")


def model_volume_around_atoms(
    coords: np.ndarray, resolution: float, apix: float = 3.0
) -> tuple[Volume, np.ndarray]:
    com = coords.mean(axis=0)
    radius = float(np.linalg.norm(coords - com, axis=1).max()) + 20.0
    n = int(np.ceil(2.0 * radius / apix))
    if n % 2 == 0:
        n += 1
    origin = com - apix * (n - 1) / 2.0
    vol = Volume(np.zeros((n, n, n), np.float32), np.full(3, apix), origin)
    vol.data = molmap(coords, vol, resolution)
    return vol, com


def ensure_model_frame(emd: Volume, structure: gemmi.Structure, pdb_id: str):
    """Keep the PDB in the EMD frame. Rigid-fit once if the deposited pair does not already sit together."""
    emd_15 = lowpass_volume(emd, COMPARE_A)
    mask = make_mask(emd_15)
    coords = atom_coords(structure)
    model_on_emd = molmap(coords, emd_15, COMPARE_A)
    cc = weighted_cc(emd_15.data, model_on_emd, mask)
    fitted = False
    print(f"  deposited map-model CC at {COMPARE_A:.0f} A: {cc:.3f}")
    if not np.isfinite(cc) or cc < FRAME_CC_MIN:
        mov, _ = model_volume_around_atoms(coords, COMPARE_A)
        poses = global_fit(emd, mov, COMPARE_A, hands=(False,))
        fine, _ = model_volume_around_atoms(coords, MODEL_FIT_A, apix=1.5)
        pose = local_refine(emd, fine, poses[False], mask, MODEL_FIT_A)
        new_coords = apply_point_transform(coords, pose["R"], pose["t"], pose["com"], False)
        set_atom_coords(structure, new_coords)
        model_on_emd = molmap(new_coords, emd_15, COMPARE_A)
        cc = weighted_cc(emd_15.data, model_on_emd, mask)
        fitted = True
        out = REFS / f"{pdb_id}_fitted.cif"
        structure.cell = gemmi.UnitCell(
            float(emd.data.shape[0] * emd.apix[0]),
            float(emd.data.shape[1] * emd.apix[1]),
            float(emd.data.shape[2] * emd.apix[2]),
            90.0,
            90.0,
            90.0,
        )
        structure.spacegroup_hm = "P 1"
        structure.make_mmcif_document().write_file(str(out))
        print(f"  fitted model into EMD, CC {cc:.3f}, wrote {out.name}")
    return structure, mask, emd_15, float(cc), fitted


def job_stats(job: int) -> tuple[float, int]:
    doc = json.loads((PROJECT / f"J{job}" / "job.json").read_text())
    gsfsc = None
    n_particles = None
    for group in doc.get("output_result_groups") or []:
        if group.get("name") == "volume":
            stats = group.get("latest_summary_stats") or {}
            # fsc_info_best is the resolution CryoSPARC reports; fsc_info is the loose-mask curve.
            info = stats.get("fsc_info_best") or stats.get("fsc_info") or {}
            gsfsc = info.get("radwn_final_A")
        if group.get("name") == "particles":
            n_particles = group.get("num_items")
    if isinstance(n_particles, list):
        n_particles = n_particles[-1]
    if gsfsc is None or n_particles is None:
        raise RuntimeError(f"J{job} is missing GS-FSC or particle count")
    return float(gsfsc), int(n_particles)


def find_filtered_map(job: int) -> Path:
    """Latest filtered refine map. A rerun leaves Jxxx_000 and Jxxx_001 side by side."""
    doc = json.loads((PROJECT / f"J{job}" / "job.json").read_text())
    for result in doc.get("output_results") or []:
        if result.get("group_name") == "volume" and result.get("name") == "map":
            rel = result["metafiles"][-1]
            path = PROJECT / rel.replace(".cs", ".mrc")
            if not path.exists():
                raise RuntimeError(f"missing filtered map {path}")
            return path
    raise RuntimeError(f"J{job} has no filtered volume map")


def read_table(path: Path) -> list[dict]:
    with path.open() as handle:
        return list(csv.DictReader(handle))


def self_test() -> None:
    rng = np.random.default_rng(0)
    n = 48
    apix = 3.0
    origin = np.array([-60.0, -72.0, -66.0])
    vol = Volume(np.zeros((n, n, n), np.float32), np.full(3, apix), origin)
    centers = np.array(
        [
            [-8.0, -6.0, 4.0],
            [14.0, -10.0, 6.0],
            [4.0, 16.0, -8.0],
            [-12.0, 8.0, 18.0],
            [18.0, 4.0, -16.0],
        ]
    )
    xx, yy, zz = np.meshgrid(
        origin[0] + np.arange(n) * apix,
        origin[1] + np.arange(n) * apix,
        origin[2] + np.arange(n) * apix,
        indexing="ij",
    )
    for c in centers:
        r2 = (xx - c[0]) ** 2 + (yy - c[1]) ** 2 + (zz - c[2]) ** 2
        vol.data += np.exp(-0.5 * r2 / 16.0).astype(np.float32)

    true_r = Rotation.from_euler("ZYZ", [35.0, 62.0, -20.0], degrees=True).as_matrix()
    true_t = np.array([12.0, -9.0, 7.0])
    com = center_of_mass(vol)
    ref_origin = np.array([-80.0, -40.0, -90.0])
    ref_apix = 3.4
    ref_n = 56
    ref = Volume(
        np.zeros((ref_n, ref_n, ref_n), np.float32),
        np.full(3, ref_apix),
        ref_origin,
    )
    pose = {"R": true_r, "t": true_t, "com": com, "mirror": False}
    ref.data = resample_pose(vol, ref, pose)
    found = global_fit(ref, vol, 15.0, hands=(False, True))[False]
    ang = np.rad2deg(
        Rotation.from_matrix(true_r.T @ found["R"]).magnitude()
    )
    t_err = float(np.linalg.norm(found["t"] - true_t))
    print(f"self-test angle error {ang:.2f} deg, translation error {t_err:.2f} A")
    if ang > 8.0 or t_err > 3.0:
        raise RuntimeError("rigid-fit self-test failed")

    pose_m = {"R": true_r, "t": true_t, "com": com, "mirror": True}
    ref.data = resample_pose(vol, ref, pose_m)
    both = global_fit(ref, vol, 15.0, hands=(False, True))
    if both[True]["search_cc"] <= both[False]["search_cc"]:
        raise RuntimeError(
            f"hand self-test failed: flipped {both[True]['search_cc']:.3f} "
            f"original {both[False]['search_cc']:.3f}"
        )
    print(
        f"self-test hand ok flipped {both[True]['search_cc']:.3f} "
        f"> original {both[False]['search_cc']:.3f}"
    )


def score_all(only: str | None = None) -> None:
    datasets = read_table(ROOT / "dataset_reference.csv")
    if only is not None:
        datasets = [ds for ds in datasets if ds["EMPIAR"] == only]
        if not datasets:
            raise SystemExit(f"EMPIAR {only} is not in dataset_reference.csv")
    jobs = read_table(JOBS_CSV)
    by_dataset: dict[str, list[dict]] = {}
    for row in jobs:
        by_dataset.setdefault(row["dataset"], []).append(row)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "dataset",
        "picker",
        "job",
        "gsfsc",
        "n_particles",
        "hand",
        "hand_margin",
        "cc_map",
        "cc_model",
        "cc_ceiling",
        "ambiguous",
        "cutoff_A",
    ]
    rows = []
    with CSV_PATH.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for ds in datasets:
            empiar = ds["EMPIAR"]
            emd_id = ds["EMD"]
            pdb_id = ds["PDB"]
            print(f"\n=== EMPIAR-{empiar} EMD-{emd_id} {pdb_id} ===")
            emd = load_volume(REFS / f"emd_{emd_id}.map")
            structure = load_model(REFS / f"{pdb_id}.cif")
            structure, mask, _emd_15, ceiling, _fitted = ensure_model_frame(emd, structure, pdb_id)
            write_volume(OUT_DIR / "full" / f"{empiar}_mask.mrc", mask, emd)
            coords = atom_coords(structure)
            ref_cache: dict[float, Volume] = {}
            model_cache: dict[float, np.ndarray] = {}

            def reference_at(cutoff: float) -> tuple[Volume, np.ndarray]:
                if cutoff not in ref_cache:
                    ref_cache[cutoff] = lowpass_volume(emd, cutoff)
                    model_cache[cutoff] = molmap(coords, ref_cache[cutoff], cutoff)
                return ref_cache[cutoff], model_cache[cutoff]

            for row in by_dataset[empiar]:
                job = int(row["job"])
                picker = row["picker"]
                gsfsc, n_particles = job_stats(job)
                cutoff = gsfsc if CUTOFF_MODE == "gsfsc" else max(COMPARE_A, gsfsc)
                print(
                    f"  {picker} J{job}: GS-FSC {gsfsc:.2f} A, N={n_particles}, cutoff {cutoff:.2f} A"
                )
                mov = load_volume(find_filtered_map(job))
                poses = global_fit(emd, mov, cutoff, hands=(False, True))
                for mirror in poses:
                    poses[mirror] = local_refine(emd, mov, poses[mirror], mask, cutoff)
                ref_lp, model_den = reference_at(cutoff)
                mov_lp = lowpass_volume(mov, cutoff)
                scores = {}
                aligned = {}
                for mirror, pose in poses.items():
                    placed = resample_pose(mov_lp, ref_lp, pose)
                    scores[mirror] = weighted_cc(ref_lp.data, placed, mask)
                    aligned[mirror] = placed
                    print(
                        f"    {'flipped' if mirror else 'original':8s} "
                        f"search {pose['search_cc']:.3f}  cc_map {scores[mirror]:.3f}"
                    )
                winner = max(scores, key=scores.get)
                loser = not winner
                cc_map = float(scores[winner])
                margin = float(scores[winner] - scores[loser])
                cc_model = float(weighted_cc(aligned[winner], model_den, mask))
                ceiling = float(weighted_cc(ref_lp.data, model_den, mask))
                hand = "flipped" if winner else "original"
                ambiguous = "yes" if margin < HAND_MARGIN else "no"
                out_map = OUT_DIR / f"{empiar}_{picker}_J{job}.mrc"
                write_volume(out_map, aligned[winner], ref_lp)
                full = resample_pose(mov, ref_lp, poses[winner])
                write_volume(OUT_DIR / "full" / f"{empiar}_{picker}_J{job}.mrc", full, ref_lp)
                record = {
                    "dataset": empiar,
                    "picker": picker,
                    "job": job,
                    "gsfsc": f"{gsfsc:.4f}",
                    "n_particles": n_particles,
                    "hand": hand,
                    "hand_margin": f"{margin:.4f}",
                    "cc_map": f"{cc_map:.4f}",
                    "cc_model": f"{cc_model:.4f}",
                    "cc_ceiling": f"{ceiling:.4f}",
                    "ambiguous": ambiguous,
                    "cutoff_A": f"{cutoff:.4f}",
                }
                rows.append(record)
                writer.writerow(record)
                handle.flush()
                print(
                    f"    -> hand {hand} margin {margin:.3f} cc_map {cc_map:.3f} "
                    f"cc_model {cc_model:.3f} ambiguous {ambiguous}"
                )
    print(f"\nWrote {CSV_PATH} ({len(rows)} rows)")


def main() -> None:
    import argparse

    global CUTOFF_MODE, OUT_DIR, CSV_PATH, JOBS_CSV
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--gsfsc",
        action="store_true",
        help="Low-pass reference and picker maps to each reconstruction GS-FSC",
    )
    parser.add_argument("--dataset", help="Score one EMPIAR ID; writes a per-dataset CSV")
    parser.add_argument("--jobs", type=Path, help="dataset,picker,workspace,job CSV (default existing_job_reference.csv)")
    parser.add_argument("--out-dir", type=Path, help="Output dir; CSV becomes <out-dir>.csv beside it")
    args = parser.parse_args()
    if args.jobs:
        JOBS_CSV = args.jobs
    if args.gsfsc:
        CUTOFF_MODE = "gsfsc"
        OUT_DIR = ROOT / "correlations_gsfsc"
        CSV_PATH = ROOT / "correlations_gsfsc.csv"
    if args.out_dir:
        OUT_DIR = args.out_dir
        CSV_PATH = args.out_dir.parent / f"{args.out_dir.name}.csv"
    if args.dataset:
        CSV_PATH = OUT_DIR / "per_dataset" / f"{CSV_PATH.stem}_{args.dataset}.csv"
        CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    print("Running rigid-fit self-test")
    self_test()
    missing = []
    for ds in read_table(ROOT / "dataset_reference.csv"):
        for path in (
            REFS / f"emd_{ds['EMD']}.map",
            REFS / f"{ds['PDB']}.cif",
        ):
            if not path.exists():
                missing.append(path.name)
    if missing:
        raise SystemExit(f"Missing references: {', '.join(missing)}")
    score_all(args.dataset)


if __name__ == "__main__":
    main()
