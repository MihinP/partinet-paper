#!/usr/bin/env python3
"""Build even/odd 2x-binned gain-corrected sums from a movie list.

Intended for Topaz Noise2Noise training. Does not apply patch motion correction;
even/odd frame sums are gain-corrected and binned by 2 to match the physical-pixel
motion-corrected averages (5760 x 4092 from 11520 x 8184 super-res K3 TIFFs).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import mrcfile
import numpy as np
from PIL import Image, ImageSequence

Image.MAX_IMAGE_PIXELS = None


def load_gain(path: Path) -> np.ndarray:
    with mrcfile.open(path, permissive=True) as m:
        gain = np.asarray(m.data, dtype=np.float32)
    if gain.ndim == 3:
        gain = gain[0]
    return gain


def bin2(img: np.ndarray) -> np.ndarray:
    h, w = img.shape
    h2, w2 = h - (h % 2), w - (w % 2)
    img = img[:h2, :w2]
    return img.reshape(h2 // 2, 2, w2 // 2, 2).mean(axis=(1, 3), dtype=np.float32)


def match_gain(frame: np.ndarray, gain: np.ndarray) -> np.ndarray:
    if frame.shape == gain.shape:
        return gain
    if frame.shape == gain.T.shape:
        return gain.T
    raise ValueError(f"gain shape {gain.shape} does not match frame {frame.shape}")


def process_movie(path: Path, gain: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    even = None
    odd = None
    with Image.open(path) as im:
        n = getattr(im, "n_frames", 1)
        print(f"  {path.name}: {im.size[0]}x{im.size[1]} {n} frames", flush=True)
        g = None
        for i, frame in enumerate(ImageSequence.Iterator(im)):
            arr = np.asarray(frame, dtype=np.float32)
            if g is None:
                g = match_gain(arr, gain)
            arr *= g
            if i % 2 == 0:
                even = arr if even is None else even + arr
            else:
                odd = arr if odd is None else odd + arr
    if even is None or odd is None:
        raise RuntimeError(f"not enough frames in {path}")
    return bin2(even), bin2(odd)


def write_mrc(path: Path, data: np.ndarray, pixel_a: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with mrcfile.new(path, overwrite=True) as m:
        m.set_data(np.ascontiguousarray(data, dtype=np.float32))
        m.voxel_size = (pixel_a, pixel_a, pixel_a)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", required=True, help="text file of movie paths")
    parser.add_argument("--gain", default=os.environ.get("GAIN"))
    parser.add_argument("--even-dir", required=True)
    parser.add_argument("--odd-dir", required=True)
    parser.add_argument("--pixel-a", type=float, default=float(os.environ.get("PIXEL_A", "0.3994")))
    args = parser.parse_args()
    movies = [
        Path(line.strip())
        for line in Path(args.list).read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    gain = load_gain(Path(args.gain))
    print(f"gain {args.gain} shape={gain.shape} n_movies={len(movies)}", flush=True)
    even_dir = Path(args.even_dir)
    odd_dir = Path(args.odd_dir)
    even_dir.mkdir(parents=True, exist_ok=True)
    odd_dir.mkdir(parents=True, exist_ok=True)
    for i, movie in enumerate(movies, 1):
        print(f"[{i}/{len(movies)}] {movie}", flush=True)
        even, odd = process_movie(movie, gain)
        stem = movie.stem
        write_mrc(even_dir / f"{stem}.mrc", even, args.pixel_a)
        write_mrc(odd_dir / f"{stem}.mrc", odd, args.pixel_a)
        print(f"  wrote {stem}.mrc even/odd {even.shape}", flush=True)
    print("make_even_odd done", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
