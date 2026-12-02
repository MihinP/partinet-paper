"""Build data/ with symlinks so evaluation never writes into training_data/.

data/images/{val,test} -> directory symlinks; data/images/train_sub -> 1,563 train images (seed 0), per-file symlinks.
"""
import random
from pathlib import Path

import yaml

from common import DATA, SRC_DATA

N_SUB = len(list((SRC_DATA / "images" / "val").iterdir()))  # same size as val (1,563)

for kind in ("images", "labels"):
    (DATA / kind).mkdir(parents=True, exist_ok=True)
    for s in ("val", "test"):
        link = DATA / kind / s
        if not link.exists():
            link.symlink_to(SRC_DATA / kind / s, target_is_directory=True)

train_imgs = sorted((SRC_DATA / "images" / "train").iterdir())
sub = sorted(random.Random(0).sample(train_imgs, N_SUB))
(DATA / "images" / "train_sub").mkdir(exist_ok=True)
(DATA / "labels" / "train_sub").mkdir(exist_ok=True)
for p in sub:
    li = DATA / "images" / "train_sub" / p.name
    if not li.exists():
        li.symlink_to(p)
    lab = SRC_DATA / "labels" / "train" / (p.stem + ".txt")
    ll = DATA / "labels" / "train_sub" / lab.name
    if lab.exists() and not ll.exists():
        ll.symlink_to(lab)
(DATA / "train_sub_list.txt").write_text("\n".join(p.name for p in sub) + "\n")

y = {s: str(DATA / "images" / s) for s in ("train_sub", "val", "test")}
y.update(train=y["train_sub"], nc=1, names=["particle"])
yaml.safe_dump(y, open(DATA / "data_local.yaml", "w"))
for s in ("train_sub", "val", "test"):
    ni = len(list((DATA / "images" / s).iterdir()))
    nl = len(list((DATA / "labels" / s).iterdir()))
    print(f"{s}: {ni} images, {nl} label files")
