#!/usr/bin/env python3
"""Cast MRC mode 12 (float16) micrographs to float32, or check outputs are finite.

JANNI computes the standard deviation in the file dtype. On a ~5760x4092
float16 image that sum overflows, the std is inf, and denoise writes an
all-infinite stack. Mode 2 inputs are left in place.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import mrcfile
import numpy as np

MODE_FLOAT16 = 12


def list_mrcs(src: Path) -> list[Path]:
    files = sorted(
        p for p in src.iterdir() if p.is_file() and p.suffix.lower() == ".mrc"
    )
    if not files:
        raise SystemExit(f"no MRC files in {src}")
    return files


def header_mode(path: Path) -> int:
    with mrcfile.open(path, permissive=True, header_only=True) as m:
        return int(m.header.mode)


def cast_dir(src: Path, dst: Path, marker: Path) -> None:
    files = list_mrcs(src)
    mode = header_mode(files[0])
    if mode != MODE_FLOAT16:
        marker.write_text(f"{src}\n{len(files)}\n")
        print(f"mode={mode} files={len(files)} denoise_src={src}", flush=True)
        return
    dst.mkdir(parents=True, exist_ok=True)
    for i, path in enumerate(files, start=1):
        this_mode = header_mode(path)
        if this_mode != MODE_FLOAT16:
            raise SystemExit(f"{path.name} is mode {this_mode}, expected {MODE_FLOAT16}")
        with mrcfile.open(path, permissive=True) as src_m:
            data = np.ascontiguousarray(np.asarray(src_m.data), dtype=np.float32)
            voxel = src_m.voxel_size
        if not np.isfinite(data).all():
            raise SystemExit(f"non-finite pixels in source {path}")
        out = dst / path.name
        with mrcfile.new(out, overwrite=True) as dst_m:
            dst_m.set_data(data)
            dst_m.voxel_size = voxel
        if i == 1 or i % 100 == 0 or i == len(files):
            print(f"  cast {i}/{len(files)} {path.name}", flush=True)
    marker.write_text(f"{dst}\n{len(files)}\n")
    print(f"mode={mode} files={len(files)} denoise_src={dst}", flush=True)


def check_dir(src: Path, n_expected: int) -> None:
    files = sorted(p for p in src.rglob("*.mrc") if p.is_file())
    if len(files) != n_expected:
        raise SystemExit(f"expected {n_expected} denoised MRCs under {src}, found {len(files)}")
    sample = files[0]
    with mrcfile.open(sample, permissive=True) as m:
        data = np.asarray(m.data)
        mode = int(m.header.mode)
    finite = int(np.isfinite(data).sum())
    if finite != data.size:
        raise SystemExit(
            f"{sample} has {data.size - finite} non-finite pixels "
            f"(dtype={data.dtype} mode={mode})"
        )
    print(
        f"finite sample {sample.name} dtype={data.dtype} "
        f"min={float(np.min(data)):.6g} max={float(np.max(data)):.6g} "
        f"n={len(files)}",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    cast = sub.add_parser("cast")
    cast.add_argument("--src", required=True, type=Path)
    cast.add_argument("--dst", required=True, type=Path)
    cast.add_argument("--marker", required=True, type=Path)

    check = sub.add_parser("check")
    check.add_argument("--src", required=True, type=Path)
    check.add_argument("--n-expected", required=True, type=int)

    args = parser.parse_args()
    if args.cmd == "cast":
        cast_dir(args.src, args.dst, args.marker)
    else:
        check_dir(args.src, args.n_expected)


if __name__ == "__main__":
    main()
