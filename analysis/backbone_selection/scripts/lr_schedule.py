"""Learning-rate schedule used for step-1 training, reconstructed exactly from partinet/DynamicDet/train_step1.py
(results.txt does not log LR). All 5 configs share hyp (scratch.p5), epochs (100), batch (16) and dataset size,
so the schedule is identical for every configuration (checked below).

- per-epoch LambdaLR with one_cycle(1, lrf, epochs): lr = lr0 * ((1 - cos(pi*e/epochs))/2 * (lrf - 1) + 1)
- warmup over nw = max(round(warmup_epochs * nb), 1000) iterations: weights 0 -> lr0*lf(epoch),
  biases warmup_bias_lr -> lr0*lf(epoch), momentum warmup_momentum -> momentum (np.interp, as in the code)
"""
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import yaml

from common import LABEL, ORDER, RESULTS, run_dir

for f in ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"):
    fm.fontManager.addfont(f"/usr/share/fonts/liberation-sans/{f}")
plt.rcParams.update({"font.family": "Liberation Sans", "pdf.fonttype": 42})

N_TRAIN = 6224  # training micrographs


def schedule(cfg):
    hyp = yaml.safe_load(open(run_dir(cfg) / "hyp.yaml"))
    opt = yaml.load(open(run_dir(cfg) / "opt.yaml"), Loader=yaml.UnsafeLoader)
    epochs, bs = opt["epochs"], opt["total_batch_size"]
    assert not opt.get("linear_lr"), "linear_lr runs not handled"
    nb = math.ceil(N_TRAIN / bs)
    nw = max(round(hyp["warmup_epochs"] * nb), 1000)
    lf = lambda x: ((1 - math.cos(x * math.pi / epochs)) / 2) * (hyp["lrf"] - 1) + 1
    it = np.arange(epochs * nb)
    ep = it // nb
    lr_w = hyp["lr0"] * np.array([lf(e) for e in ep])
    lr_b, mom = lr_w.copy(), np.full(len(it), hyp["momentum"])
    w = it <= nw
    lr_w[w] = [np.interp(i, [0, nw], [0.0, hyp["lr0"] * lf(e)]) for i, e in zip(it[w], ep[w])]
    lr_b[w] = [np.interp(i, [0, nw], [hyp["warmup_bias_lr"], hyp["lr0"] * lf(e)]) for i, e in zip(it[w], ep[w])]
    mom[w] = np.interp(it[w], [0, nw], [hyp["warmup_momentum"], hyp["momentum"]])
    key = (hyp["lr0"], hyp["lrf"], hyp["warmup_epochs"], hyp["warmup_bias_lr"], hyp["momentum"], epochs, bs)
    return it / nb, lr_w, lr_b, mom, nw / nb, key, hyp


def main():
    S = {c: schedule(c) for c in ORDER}
    keys = {S[c][5] for c in ORDER}
    assert len(keys) == 1, f"schedules differ between configs: {keys}"
    x, lr_w, lr_b, mom, wu, _, hyp = S[ORDER[0]]

    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw=dict(width_ratios=[1.6, 1], wspace=0.3))
    ax[0].plot(x, lr_w, color="#3182bd", lw=1.6, label="Weights")
    ax[0].axvspan(0, wu, color="#dddddd", lw=0)
    ax[0].text(wu + 1, 0.0105, f"warmup ({wu:.0f} epochs)", fontsize=8, va="bottom", color="#555555")
    ax[0].set(xlabel="Epoch", ylabel="Learning rate (weights)", xlim=(0, 100), ylim=(0, 0.0125))
    ax[0].set_title("a", loc="left", fontweight="bold")
    ax[0].annotate(f"lr0 = {hyp['lr0']:g}", (wu, hyp["lr0"]), xytext=(15, 0.0098), fontsize=8,
                   arrowprops=dict(arrowstyle="-", lw=0.6, color="#555555"))
    ax[0].annotate(f"final = lr0 × lrf = {hyp['lr0'] * hyp['lrf']:g}", (99, lr_w[-1]), xytext=(52, 0.0008),
                   fontsize=8, arrowprops=dict(arrowstyle="-", lw=0.6, color="#555555"))

    z = x <= 6
    ax[1].plot(x[z], lr_w[z], color="#3182bd", lw=1.6, label="Weights")
    ax[1].plot(x[z], lr_b[z], color="#de2d26", lw=1.0, ls="--", label="Biases")
    ax[1].axvspan(0, wu, color="#dddddd", lw=0)
    ax[1].set(xlabel="Epoch", ylabel="Learning rate", xlim=(0, 6))
    ax[1].set_title("b", loc="left", fontweight="bold")
    a2 = ax[1].twinx()
    a2.plot(x[z], mom[z], color="#555555", lw=1.0, ls=":", label="Momentum")
    a2.set_ylabel("Momentum")
    a2.set_ylim(0.78, 0.95)
    h1, l1 = ax[1].get_legend_handles_labels(); h2, l2 = a2.get_legend_handles_labels()
    ax[1].legend(h1 + h2, l1 + l2, frameon=False, fontsize=8, loc="center right")
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    a2.spines[["top"]].set_visible(False)
    for ext in ("png", "pdf"):
        fig.savefig(RESULTS / f"lr_schedule.{ext}", dpi=300, bbox_inches="tight")
    print("identical for:", ", ".join(LABEL[c] for c in ORDER))
    print(f"lr0={hyp['lr0']} lrf={hyp['lrf']} warmup={wu:.2f} epochs; lr at epoch 0/50/99 after warmup: "
          f"{lr_w[x >= 50][0]:.5f} (ep50), {lr_w[-1]:.5f} (ep99)")
    print("wrote", RESULTS / "lr_schedule.png")


if __name__ == "__main__":
    main()
