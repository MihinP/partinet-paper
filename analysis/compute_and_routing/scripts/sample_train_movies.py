#!/usr/bin/env python3
"""Write a reproducible list of N_TRAIN_MOVIES TIFF movies for denoiser training."""
from __future__ import annotations

import argparse
import os
import random
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--movie-dir", default=os.environ.get("MOVIE_DIR"))
    parser.add_argument("--n", type=int, default=int(os.environ.get("N_TRAIN_MOVIES", "50")))
    parser.add_argument("--seed", type=int, default=int(os.environ.get("TRAIN_SEED", "42")))
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    movie_dir = Path(args.movie_dir)
    movies = sorted(
        p
        for p in movie_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".tif" and not p.name.endswith(".tif.jpg")
    )
    if len(movies) < args.n:
        raise SystemExit(f"only {len(movies)} movies in {movie_dir}, need {args.n}")
    rng = random.Random(args.seed)
    chosen = rng.sample(movies, args.n)
    chosen.sort(key=lambda p: p.name)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(str(p.resolve()) + "\n" for p in chosen))
    print(f"wrote {len(chosen)} movies to {out}")


if __name__ == "__main__":
    main()
