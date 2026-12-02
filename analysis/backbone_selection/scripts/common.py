"""Shared helpers for the backbone-selection experiment (reviewer W6 val/test gap)."""
import os
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
DATA = ROOT / "data"
RESULTS = ROOT / "results"
SRC_DATA = ROOT.parent / "training_data" / "data_split_csndenoise"

# run dir -> backbone name used in partinet/DynamicDet/cfg/dy-<name>-step1.yaml
CONFIGS = {
    "yolov7": "step1_cfg_yolov7_exp",
    "yolov7x": "step1_cfg_yolov7x_exp3",
    "yolov7-w6": "step1_cfg_yolov7-w6_exp3",
    "yolov7-e6": "step1_cfg_yolov7-e6_exp4",
    "yolov7-e6e": "step1_cfg_yolov7-e6e_exp3",
}
ORDER = list(CONFIGS)  # array index order for SLURM
LABEL = {"yolov7": "YOLOv7", "yolov7x": "YOLOv7-X", "yolov7-w6": "YOLOv7-W6",
         "yolov7-e6": "YOLOv7-E6", "yolov7-e6e": "YOLOv7-E6E"}

SPLITS = ("train_sub", "val", "test")

# Held-out test datasets, keyed by filename pattern (verified: no filename or session overlap with train/val).
TEST_GROUPS = [
    ("UreaseSingle", r"^UreaseSingle_"),
    ("Urease", r"^Urease_"),
    ("18jam15a", r"^18jam15a_"),
    ("ja", r"^ja_"),
    ("Falcon", r"^Falcon_"),
    ("HCN1apo", r"^HCN1apo_"),
    ("FoilHole_20200224", r"^FoilHole_.*_20200224_"),
    ("stack_101016-2", r"^stack_101016-2_"),
]


def test_group(name):
    for g, pat in TEST_GROUPS:
        if re.search(pat, name):
            return g
    return "other"


def run_dir(cfg):
    return RUNS / CONFIGS[cfg]


def img_size(cfg):
    opt = yaml.load(open(run_dir(cfg) / "opt.yaml"), Loader=yaml.UnsafeLoader)  # own file; has python/tuple tag
    return int(opt["img_size"][1])  # test size


def load_model(cfg, device):
    """Step-1 model (non-dynamic), weights = ckpt['model'] (EMA: checkpoints were strip_optimizer'd)."""
    import torch
    import partinet.DynamicDet
    from partinet.DynamicDet.models.yolo import Model
    from partinet.DynamicDet.utils.torch_utils import intersect_dicts

    yaml_path = os.path.join(partinet.DynamicDet.__path__[0], "cfg", f"dy-{cfg}-step1.yaml")
    model = Model(yaml_path, ch=3, nc=1)
    ckpt = torch.load(run_dir(cfg) / "best.pt", map_location="cpu", weights_only=False)
    sd = ckpt["ema"] if ckpt.get("ema") else ckpt["model"]
    if not isinstance(sd, dict):  # full module saved
        sd = sd.float().state_dict()
    msd = model.state_dict()
    inter = intersect_dicts(sd, msd)
    missing = [k for k in msd if k not in inter and not k.endswith("num_batches_tracked")]
    if missing:
        raise RuntimeError(f"{cfg}: {len(missing)} model keys not in checkpoint, e.g. {missing[:5]}")
    model.load_state_dict(inter, strict=False)
    n_params = sum(p.numel() for p in model.parameters())
    for p in model.parameters():
        p.requires_grad = False
    model.float().fuse().eval().to(device)
    return model, n_params
