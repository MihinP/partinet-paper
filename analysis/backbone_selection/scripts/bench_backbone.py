"""E3: measured cost of one step-1 backbone on the actual GPU and micrographs.

Params (all weights in the step-1 model, before fusing), GFLOPs (torch FlopCounterMode, square native input),
end-to-end throughput (imread + letterbox + forward + NMS at `partinet detect` defaults conf 0.1 / IoU 0.2),
forward-only latency, and peak GPU memory. Batch 1, fp16, fused model.
Usage: python bench_backbone.py <cfg>
"""
import json
import statistics
import sys
import time

import cv2
import numpy as np
import torch
from torch.utils.flop_counter import FlopCounterMode

from common import DATA, RESULTS, img_size, load_model

from partinet.DynamicDet.utils.datasets import letterbox
from partinet.DynamicDet.utils.general import non_max_suppression

N_IMG, N_WARM, N_REP = 200, 20, 3


def main(cfg):
    device = torch.device("cuda:0")
    model, n_params = load_model(cfg, device)
    gs = max(int(model.stride.max()), 32)
    s = img_size(cfg)
    with torch.no_grad(), FlopCounterMode(display=False) as fc:
        model(torch.zeros(1, 3, s, s, device=device))
    gflops = fc.get_total_flops() / 1e9
    model.half()

    files = sorted((DATA / "images" / "test").iterdir())
    files = [str(f) for f in files[:: max(1, len(files) // N_IMG)][:N_IMG]]  # spread over all test datasets

    def one(path, sync_fwd=None):
        im0 = cv2.imread(path)
        im = letterbox(im0, s, stride=gs)[0][:, :, ::-1].transpose(2, 0, 1)
        im = torch.from_numpy(np.ascontiguousarray(im)).to(device).half()[None] / 255.0
        with torch.no_grad():
            if sync_fwd is not None:
                torch.cuda.synchronize(); t = time.perf_counter()
            out = model(im)[0]
            if sync_fwd is not None:
                torch.cuda.synchronize(); sync_fwd.append(time.perf_counter() - t)
            det = non_max_suppression(out, conf_thres=0.1, iou_thres=0.2)
        return det[0].shape[0]

    for f in files[:N_WARM]:
        one(f)
    torch.cuda.reset_peak_memory_stats()
    fps, fwd_ms = [], []
    for _ in range(N_REP):
        torch.cuda.synchronize(); t = time.perf_counter()
        for f in files:
            one(f)
        torch.cuda.synchronize()
        fps.append(len(files) / (time.perf_counter() - t))
    fwd = []
    for f in files:
        one(f, sync_fwd=fwd)
    r = dict(cfg=cfg, gpu=torch.cuda.get_device_name(0), img_size=s, params_M=n_params / 1e6, gflops=gflops,
             fps_end2end=statistics.median(fps), fps_reps=fps, fwd_ms_median=1e3 * statistics.median(fwd),
             peak_mem_GB=torch.cuda.max_memory_allocated() / 1e9, n_images=len(files))
    RESULTS.mkdir(exist_ok=True)
    json.dump(r, open(RESULTS / f"{cfg}_bench.json", "w"), indent=1)
    print(json.dumps(r))


if __name__ == "__main__":
    main(sys.argv[1])
