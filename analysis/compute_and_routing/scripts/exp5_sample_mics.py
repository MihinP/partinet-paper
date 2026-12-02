#!/usr/bin/env python3
"""Draw the same three micrographs with PartiNet picks for each exp5 condition."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path("/vast/scratch/users/perera.m/v2_revisions_partinet/compute_ablation")
OUT = ROOT / "exp5_denoise_pick" / "figures"
SCORE = ROOT / "scripts" / "score_picks.py"
BIN = 8
RADIUS_PX = 250

CONDITIONS = [
    (
        "raw",
        Path("/vast/scratch/users/perera.m/v2_revisions_partinet/EMPIAR_10676/16bit_motioncorrect"),
        ROOT / "exp1_raw_gpu/partinet/gpu4/partinet_particles.star",
    ),
    (
        "partinet_denoise",
        ROOT / "exp2_pretrained_denoise/partinet/denoise/denoised",
        ROOT / "exp2_pretrained_denoise/partinet/detect/partinet_particles.star",
    ),
    (
        "janni",
        ROOT / "exp3_trained_denoise/cryolo/janni_denoise/denoised/input_float32",
        ROOT / "exp5_denoise_pick/janni/partinet_particles.star",
    ),
    (
        "topaz",
        ROOT / "exp3_trained_denoise/topaz/denoise/denoised",
        ROOT / "exp5_denoise_pick/topaz/partinet_particles.star",
    ),
    (
        "cryosparc",
        ROOT / "exp5_denoise_pick/cryosparc/images",
        ROOT / "exp5_denoise_pick/cryosparc/partinet_particles.star",
    ),
]


def load_score():
    spec = importlib.util.spec_from_file_location("score_picks", SCORE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def index_images(directory: Path) -> dict[str, Path]:
    out = {}
    for path in directory.iterdir():
        if path.suffix.lower() not in {".mrc", ".png", ".jpg", ".jpeg"}:
            continue
        if not path.is_file():
            continue
        out[Path(path.name).stem] = path
    return out


def load_gray(path: Path) -> np.ndarray:
    if path.suffix.lower() == ".mrc":
        import mrcfile

        with mrcfile.open(path, permissive=True) as handle:
            data = np.asarray(handle.data)
        if data.ndim == 3:
            data = data[0]
        data = np.asarray(data, dtype=np.float32)
        finite = np.isfinite(data)
        if not finite.all():
            data = np.where(finite, data, np.nanmedian(data))
        lo, hi = np.percentile(data, (1, 99))
        if hi <= lo:
            hi = lo + 1
        data = np.clip((data - lo) / (hi - lo), 0, 1)
        return (data * 255).astype(np.uint8)
    image = Image.open(path).convert("L")
    return np.asarray(image)


def picks_for(mod, star: Path) -> dict[str, np.ndarray]:
    grouped = mod.load_named_star(star)
    by_stem = {}
    # load_named_star keys are normalized mic keys, not stems.
    # Re-read rows so the stem matches the image filename.
    for columns, values in mod.iter_star_rows(star):
        if "_rlnCoordinateX" not in columns or "_rlnMicrographName" not in columns:
            continue
        xi = columns.index("_rlnCoordinateX")
        yi = columns.index("_rlnCoordinateY")
        name = values[columns.index("_rlnMicrographName")]
        stem = Path(name).stem
        by_stem.setdefault(stem, []).append((float(values[xi]), float(values[yi])))
    return {stem: np.asarray(pts, dtype=np.float64) for stem, pts in by_stem.items()}


def render(image: np.ndarray, picks: np.ndarray | None, title: str, dest: Path) -> None:
    small = image[::BIN, ::BIN]
    rgb = Image.fromarray(small, mode="L").convert("RGB")
    draw = ImageDraw.Draw(rgb)
    rad = max(2, RADIUS_PX / BIN)
    if picks is not None and len(picks):
        for x, y in picks:
            cx, cy = x / BIN, y / BIN
            draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=(40, 220, 80), width=1)
    draw.text((8, 8), title, fill=(255, 220, 40))
    dest.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(dest)


def main() -> None:
    mod = load_score()
    indexes = []
    pick_maps = []
    for name, images, star in CONDITIONS:
        if not star.is_file():
            raise SystemExit(f"missing star for {name}: {star}")
        indexes.append(index_images(images))
        pick_maps.append(picks_for(mod, star))
        print(f"{name}: images={len(indexes[-1])} mics_with_picks={len(pick_maps[-1])}", flush=True)
    common = set(indexes[0])
    for index in indexes[1:]:
        common &= set(index)
    # Prefer micrographs that every condition actually picked on.
    picked = common
    for picks in pick_maps:
        picked &= set(picks)
    stems = sorted(picked or common)[:3]
    if len(stems) < 3:
        raise SystemExit(f"need 3 shared micrographs, found {len(stems)}")
    print("stems", stems, flush=True)
    for stem in stems:
        for (name, _images, _star), index, picks in zip(CONDITIONS, indexes, pick_maps):
            gray = load_gray(index[stem])
            render(gray, picks.get(stem), name, OUT / f"{stem}__{name}.png")
            print(f"  wrote {stem}__{name}.png", flush=True)


if __name__ == "__main__":
    main()
