"""Soft static masks for the 10389 CryoTransformer soft-mask test (replaces Volume Tools, which OOMs at the
lane's fixed 8 GB for CPU jobs). Same recipe as the Volume Tools jobs J1608/J1609/J1612:
lowpass 15 A (Butterworth order 10) -> threshold (0.15 x max) -> fill holes -> dilate 8 px -> cosine soft edge 31 px."""
import glob, sys
import numpy as np, mrcfile
from scipy import ndimage
P = "/vast/cryoem/cryoem_scratch/lab_shakeel/perera.m/CS-20241113-partinetcomparison"
OUT = "/vast/scratch/users/perera.m/v2_revisions_partinet/cryoppp_ablation/softmask"
REPS = {"r1": ("J1185", 0.0110), "r2": ("J1188", 0.0108), "r3": ("J1193", 0.0110)}
for r, (u, thr) in REPS.items():
    f = sorted(glob.glob(f"{P}/{u}/{u}_0*_volume_map.mrc"))[-1]
    with mrcfile.open(f) as m:
        v = m.data.astype(np.float32); ps = float(m.voxel_size.x)
    N = v.shape[0]; k = np.fft.fftfreq(N) / ps
    R = np.sqrt(k[:, None, None]**2 + k[None, :, None]**2 + k[None, None, :]**2)
    lp = np.real(np.fft.ifftn(np.fft.fftn(v) / np.sqrt(1 + (R * 15.0)**20))).astype(np.float32)
    del R
    b = ndimage.binary_fill_holes(lp > thr)
    lab, n = ndimage.label(b); sizes = ndimage.sum(b, lab, range(1, n + 1))
    b = lab == (1 + int(np.argmax(sizes)))                     # keep the main body only
    d = ndimage.distance_transform_edt(~b).astype(np.float32)  # distance (px) outside the binary mask
    mask = np.where(d <= 8, 1.0, np.where(d <= 39, 0.5 * (1 + np.cos(np.pi * (d - 8) / 31)), 0.0)).astype(np.float32)
    out = f"{OUT}/10389_ct_softmask_{r}.mrc"
    with mrcfile.new(out, overwrite=True) as m:
        m.set_data(mask); m.voxel_size = ps
    print(r, u, f, "thr", thr, "components", n, "core vol %.2f M A^3" % (b.sum() * ps**3 / 1e6),
          "mask>0.5 vol %.2f M A^3" % ((mask > 0.5).sum() * ps**3 / 1e6), "->", out, flush=True)
