#!/usr/bin/env python3
"""Write Topaz even/odd MRC half-sums into JANNI even/odd using movie basenames.

JANNI skips create_image_pair when even/odd averages with the same filename as
the movie already exist, avoiding LZW TIFF reads that need imagecodecs.
Files are written as TIFF (movie basename) so JANNI can load them later.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import mrcfile
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def write_tiff(src_mrc: Path, dest: Path) -> None:
    with mrcfile.open(src_mrc, permissive=True) as m:
        arr = np.asarray(m.data, dtype=np.float32)
    if arr.ndim == 3:
        arr = arr[0]
    dest.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="F").save(dest, format="TIFF")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--movie-list", required=True)
    parser.add_argument("--src-even", required=True)
    parser.add_argument("--src-odd", required=True)
    parser.add_argument("--dst-even", required=True)
    parser.add_argument("--dst-odd", required=True)
    args = parser.parse_args()
    src_even = Path(args.src_even)
    src_odd = Path(args.src_odd)
    dst_even = Path(args.dst_even)
    dst_odd = Path(args.dst_odd)
    dst_even.mkdir(parents=True, exist_ok=True)
    dst_odd.mkdir(parents=True, exist_ok=True)
    movies = [
        Path(line.strip())
        for line in Path(args.movie_list).read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    n = 0
    for movie in movies:
        stem = movie.stem
        src_e = src_even / f"{stem}.mrc"
        src_o = src_odd / f"{stem}.mrc"
        if not src_e.is_file() or not src_o.is_file():
            raise SystemExit(f"missing even/odd MRC for {movie.name}: {src_e} {src_o}")
        write_tiff(src_e, dst_even / movie.name)
        write_tiff(src_o, dst_odd / movie.name)
        n += 1
        print(f"  {movie.name}", flush=True)
    print(f"seeded {n} even/odd TIFF pairs into {dst_even} and {dst_odd}")


if __name__ == "__main__":
    main()
