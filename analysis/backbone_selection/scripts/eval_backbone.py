"""E1: evaluate one step-1 backbone on one split with training-time validation settings.

Mirrors partinet/DynamicDet/test.py (conf 0.001, NMS IoU 0.6, rect, pad 0.5, fp16; batch 8 to fit A30 24 GB) but
uses the step-1 cfg and saves per-image statistics for the bootstrap (E2).
Usage: python eval_backbone.py <cfg> <split>
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
import yaml

from common import DATA, RESULTS, img_size, load_model, test_group

from partinet.DynamicDet.utils.datasets import create_dataloader
from partinet.DynamicDet.utils.general import box_iou, check_img_size, non_max_suppression, scale_coords, xywh2xyxy
from partinet.DynamicDet.utils.metrics import ap_per_class


def summarize(correct, conf, pcls, tcls):
    p, r, ap, f1, _ = ap_per_class(correct, conf, pcls, tcls, plot=False)
    return dict(P=float(p.mean()), R=float(r.mean()), F1=float(f1.mean()),
                mAP50=float(ap[:, 0].mean()), mAP50_95=float(ap.mean(1).mean()))


def main(cfg, split, batch_size=8, conf_thres=0.001, iou_thres=0.6):
    device = torch.device("cuda:0")
    model, _ = load_model(cfg, device)
    model.half()
    gs = max(int(model.stride.max()), 32)
    imgsz = check_img_size(img_size(cfg), s=gs)
    data = yaml.safe_load(open(DATA / "data_local.yaml"))
    opt = argparse.Namespace(single_cls=False)
    loader = create_dataloader(data[split], imgsz, batch_size, gs, opt, pad=0.5, rect=True, workers=8,
                               prefix=f"{split}: ")[0]
    iouv = torch.linspace(0.5, 0.95, 10, device=device)
    names, ntgt, P_correct, P_conf, P_cls, P_img = [], [], [], [], [], []
    model(torch.zeros(1, 3, imgsz, imgsz, device=device).half())
    for img, targets, paths, shapes in loader:
        img = img.to(device, non_blocking=True).half() / 255.0
        targets = targets.to(device)
        nb, _, h, w = img.shape
        with torch.no_grad():
            out, _ = model(img)
            targets[:, 2:] *= torch.tensor([w, h, w, h], device=device)
            out = non_max_suppression(out, conf_thres=conf_thres, iou_thres=iou_thres, labels=[], multi_label=True)
        for si, pred in enumerate(out):
            labels = targets[targets[:, 0] == si, 1:]
            nl = len(labels)
            idx = len(names)
            names.append(Path(paths[si]).name)
            ntgt.append(nl)
            if len(pred) == 0:
                continue
            predn = pred.clone()
            scale_coords(img[si].shape[1:], predn[:, :4], shapes[si][0], shapes[si][1])
            correct = torch.zeros(pred.shape[0], 10, dtype=torch.bool, device=device)
            if nl:  # identical matching to test.py (single class)
                detected = []
                tcls_t = labels[:, 0]
                tbox = xywh2xyxy(labels[:, 1:5])
                scale_coords(img[si].shape[1:], tbox, shapes[si][0], shapes[si][1])
                for c in torch.unique(tcls_t):
                    ti = (c == tcls_t).nonzero(as_tuple=False).view(-1)
                    pi = (c == pred[:, 5]).nonzero(as_tuple=False).view(-1)
                    if pi.shape[0]:
                        ious, i = box_iou(predn[pi, :4], tbox[ti]).max(1)
                        dset = set()
                        for j in (ious > iouv[0]).nonzero(as_tuple=False):
                            d = ti[i[j]]
                            if d.item() not in dset:
                                dset.add(d.item())
                                detected.append(d)
                                correct[pi[j]] = ious[j] > iouv
                                if len(detected) == nl:
                                    break
            P_correct.append(correct.cpu().numpy())
            P_conf.append(pred[:, 4].float().cpu().numpy())
            P_cls.append(pred[:, 5].float().cpu().numpy())
            P_img.append(np.full(len(pred), idx, dtype=np.int32))

    correct = np.concatenate(P_correct) if P_correct else np.zeros((0, 10), bool)
    conf, pcls, pimg = (np.concatenate(x) for x in (P_conf, P_cls, P_img))
    ntgt = np.array(ntgt, dtype=np.int32)
    tcls = np.zeros(ntgt.sum())  # single class
    groups = np.array([test_group(n) if split == "test" else "in-dist" for n in names])
    RESULTS.mkdir(exist_ok=True)
    np.savez_compressed(RESULTS / f"{cfg}_{split}.npz", correct=correct, conf=conf, pcls=pcls, pimg=pimg,
                        ntgt=ntgt, names=np.array(names), groups=groups)
    s = summarize(correct, conf, pcls, tcls)
    s.update(cfg=cfg, split=split, images=len(names), targets=int(ntgt.sum()), img_size=imgsz,
             conf_thres=conf_thres, iou_thres=iou_thres)
    json.dump(s, open(RESULTS / f"{cfg}_{split}.json", "w"), indent=1)
    print(json.dumps(s))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
