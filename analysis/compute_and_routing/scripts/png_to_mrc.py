#!/usr/bin/env python3
"""Convert 8-bit PNG micrographs (PartiNet denoise output) to int16 MRC (mode 1).

Topaz cannot read PNG, so Topaz and crYOLO pick on these MRCs. Pixel values are unchanged (0-255).
Existing outputs are skipped, so a rerun resumes.

    python3 scripts/png_to_mrc.py --src DIR --dst DIR [--workers N]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mrcfile
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def convert(args: tuple[Path, Path]) -> str:
    src, dst = args
    if dst.is_file() and dst.stat().st_size > 0:
        return "skip"
    arr = np.asarray(Image.open(src).convert("L"), dtype=np.int16)
    tmp = dst.with_suffix(".mrc.part")
    with mrcfile.new(tmp, overwrite=True) as m:
        m.set_data(arr)
    tmp.rename(dst)
    return "done"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True)
    parser.add_argument("--dst", required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    src, dst = Path(args.src), Path(args.dst)
    dst.mkdir(parents=True, exist_ok=True)
    pngs = sorted(src.glob("*.png"))
    if not pngs:
        raise SystemExit(f"no PNG files in {src}")
    jobs = [(p, dst / f"{p.stem}.mrc") for p in pngs]
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(convert, jobs, chunksize=8))
    n_mrc = len(list(dst.glob("*.mrc")))
    print(f"converted {results.count('done')}, skipped {results.count('skip')}; {n_mrc} MRCs in {dst}")
    if n_mrc != len(pngs):
        raise SystemExit(f"expected {len(pngs)} MRCs, found {n_mrc}")


if __name__ == "__main__":
    main()
