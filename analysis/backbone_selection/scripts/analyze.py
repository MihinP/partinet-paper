"""E1-E4 analysis (CPU). Reads results/*.json|npz and runs/*/results.txt; writes results/*.csv|md and fig_backbone.png/pdf."""
import json
import multiprocessing as mp
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import LABEL, ORDER, RESULTS, run_dir

import partinet.DynamicDet.utils.general  # noqa: F401  (import first: avoids circular import in metrics)
from partinet.DynamicDet.utils.metrics import compute_ap

N_BOOT, SEED = 2000, 0
REF = "yolov7-w6"


def load_npz(cfg, split):
    z = np.load(RESULTS / f"{cfg}_{split}.npz")
    order = np.argsort(-z["conf"])  # same ordering as ap_per_class
    return dict(tp=z["correct"][order], pimg=z["pimg"][order], ntgt=z["ntgt"], names=z["names"], groups=z["groups"])


def weighted_ap(d, w, j=0):
    """AP at IoU column j with per-image multiplicities w (bootstrap). w=1 reproduces ap_per_class exactly."""
    wp = w[d["pimg"]]
    keep = wp > 0
    tp = d["tp"][keep, j].astype(float)
    wp = wp[keep]
    n_l = float((w * d["ntgt"]).sum())
    if n_l == 0 or len(tp) == 0:
        return np.nan
    tpc = np.cumsum(wp * tp)
    fpc = np.cumsum(wp * (1 - tp))
    return compute_ap(tpc / (n_l + 1e-16), tpc / (tpc + fpc))[0]


_D, _W = None, None


def _boot_one(b):
    return [weighted_ap(_D[c], _W[b]) for c in ORDER]


def training_curves():
    rows = []
    for c in ORDER:
        for line in open(run_dir(c) / "results.txt"):
            f = line.split()
            rows.append(dict(cfg=c, epoch=int(f[0].split("/")[0]), train_box=float(f[2]), train_obj=float(f[3]),
                             P=float(f[8]), R=float(f[9]), mAP50=float(f[10]), mAP50_95=float(f[11]),
                             val_box=float(f[12]), val_obj=float(f[13])))
    return pd.DataFrame(rows)


def main():
    curves = training_curves()
    curves.to_csv(RESULTS / "training_curves.csv", index=False)

    # ---------------- E1: summary metrics per split + reproduction check ----------------
    e1 = pd.DataFrame([json.load(open(RESULTS / f"{c}_{s}.json")) for c in ORDER for s in ("train_sub", "val", "test")])
    e1.to_csv(RESULTS / "E1_metrics_long.csv", index=False)
    wide = e1.pivot(index="cfg", columns="split", values=["P", "R", "F1", "mAP50", "mAP50_95"]).loc[ORDER]
    last = curves.groupby("cfg").tail(1).set_index("cfg").loc[ORDER]
    repro = pd.DataFrame({"val_mAP50_trainlog": last.mAP50, "val_mAP50_eval": wide[("mAP50", "val")],
                          "val_mAP50_95_trainlog": last.mAP50_95, "val_mAP50_95_eval": wide[("mAP50_95", "val")]})
    repro["max_abs_diff"] = np.maximum((repro.iloc[:, 0] - repro.iloc[:, 1]).abs(), (repro.iloc[:, 2] - repro.iloc[:, 3]).abs())
    repro.to_csv(RESULTS / "check_reproduction.csv")
    print("\n== Reproduction check (eval vs epoch-99 results.txt) ==\n", repro.round(4).to_string())

    # ---------------- E2: bootstrap on test (stratified by held-out dataset, paired across configs) -------------
    D = {c: load_npz(c, "test") for c in ORDER}
    names = D[ORDER[0]]["names"]
    for c in ORDER:
        assert (D[c]["names"] == names).all(), "image order differs between configs"
    groups = D[ORDER[0]]["groups"]
    # exactness check: weighted AP with w=1 == ap_per_class result from the GPU job
    for c in ORDER:
        a = weighted_ap(D[c], np.ones(len(names)))
        assert abs(a - wide.loc[c, ("mAP50", "test")]) < 1e-9, (c, a, wide.loc[c, ("mAP50", "test")])
    print("\nCPU recompute of test mAP50 matches GPU eval exactly for all configs.")

    rng = np.random.default_rng(SEED)
    gidx = [np.where(groups == g)[0] for g in np.unique(groups)]
    W = np.zeros((N_BOOT, len(names)))  # all resampling weights drawn up front -> deterministic regardless of workers
    for b in range(N_BOOT):
        for ix in gidx:
            np.add.at(W[b], rng.choice(ix, size=len(ix), replace=True), 1)
    global _D, _W
    _D, _W = D, W
    with mp.get_context("fork").Pool(int(os.environ.get("SLURM_CPUS_PER_TASK", 4))) as pool:
        boot = np.array(pool.map(_boot_one, range(N_BOOT), chunksize=25))
    print(f"bootstrap done: {N_BOOT} resamples", flush=True)
    np.save(RESULTS / "E2_bootstrap_test_mAP50.npy", boot)
    pt = np.array([wide.loc[c, ("mAP50", "test")] for c in ORDER])
    ci = np.percentile(boot, [2.5, 97.5], axis=0)
    r = ORDER.index(REF)
    diff = boot[:, r][:, None] - boot
    e2 = pd.DataFrame({"cfg": ORDER, "test_mAP50": pt, "ci_lo": ci[0], "ci_hi": ci[1],
                       f"W6_minus_cfg": pt[r] - pt,
                       "diff_ci_lo": np.percentile(diff, 2.5, axis=0), "diff_ci_hi": np.percentile(diff, 97.5, axis=0),
                       "P_boot_W6_rank1": [np.mean(boot.argmax(1) == r)] * len(ORDER),
                       "P_boot_cfg_rank1": [np.mean(boot.argmax(1) == i) for i in range(len(ORDER))]})
    e2["W6_significantly_worse"] = e2.diff_ci_hi < 0
    e2.loc[e2.cfg == REF, ["diff_ci_lo", "diff_ci_hi", "W6_significantly_worse"]] = np.nan
    e2.to_csv(RESULTS / "E2_test_bootstrap.csv", index=False)
    print(f"\n== E2 test mAP50, 95% CI (stratified bootstrap n={N_BOOT}); paired diff W6 - cfg ==\n", e2.round(4).to_string(index=False))

    per = pd.DataFrame({c: {g: weighted_ap(D[c], (groups == g).astype(float)) for g in np.unique(groups)} for c in ORDER})
    per_rank = per.rank(axis=1, ascending=False).astype(int)
    per.columns = [LABEL[c] for c in per.columns]
    per_rank.columns = per.columns
    per["n_images"] = [int((groups == g).sum()) for g in per.index]
    per.to_csv(RESULTS / "E2_test_per_dataset_mAP50.csv")
    per_rank.to_csv(RESULTS / "E2_test_per_dataset_rank.csv")
    print("\n== Test mAP50 per held-out dataset ==\n", per.round(3).to_string())
    print("\n== Rank per held-out dataset (1 = best) ==\n", per_rank.to_string())
    print("\nMean rank:", per_rank.mean().round(2).to_dict())

    # aggregation sensitivity: pooled vs macro (mean over datasets), with/without 18jam15a (labels suspect: ~0 for all)
    ones = np.ones(len(names)); ex = (groups != "18jam15a").astype(float)
    agg = pd.DataFrame({
        "pooled_all": [weighted_ap(D[c], ones) for c in ORDER],
        "pooled_excl_18jam15a": [weighted_ap(D[c], ex) for c in ORDER],
        "macro_all": per[[LABEL[c] for c in ORDER]].mean().values,
        "macro_excl_18jam15a": per.drop(index="18jam15a")[[LABEL[c] for c in ORDER]].mean().values}, index=ORDER)
    for k in list(agg.columns):
        agg[k + "_rank"] = agg[k].rank(ascending=False).astype(int)
    agg.to_csv(RESULTS / "E2_test_aggregation_sensitivity.csv")
    print("\n== Test mAP50 under different aggregations ==\n", agg.round(3).to_string())

    # ---------------- E3 bench ----------------
    bench = pd.DataFrame([json.load(open(RESULTS / f"{c}_bench.json")) for c in ORDER]).set_index("cfg").loc[ORDER]

    # ---------------- Supp Table 3 ----------------
    t = pd.DataFrame(index=ORDER)
    t["Config"] = [LABEL[c] for c in ORDER]
    t["Params (M)"] = bench.params_M.round(1)
    t["GFLOPs"] = bench.gflops.round(0).astype(int)
    t["Input"] = bench.img_size
    t["Model FPS (A30, fwd)"] = (1000 / bench.fwd_ms_median).round(1)
    t["FPS (A30, end-to-end)"] = bench.fps_end2end.round(2)
    t["Peak GPU mem (GB)"] = bench.peak_mem_GB.round(2)
    for s, nm in (("train_sub", "Train-sub"), ("val", "Val"), ("test", "Test")):
        for m in ("P", "R", "mAP50", "mAP50_95"):
            t[f"{nm} {m}"] = wide[(m, s)].round(3)
    t["Test mAP50 95% CI"] = [f"[{lo:.3f}, {hi:.3f}]" for lo, hi in zip(ci[0], ci[1])]
    t["Train-Val mAP50 gap"] = (wide[("mAP50", "train_sub")] - wide[("mAP50", "val")]).round(3)
    t["Val-Test mAP50 gap"] = (wide[("mAP50", "val")] - wide[("mAP50", "test")]).round(3)
    t["Val rank"] = wide[("mAP50", "val")].rank(ascending=False).astype(int)
    t["Test rank"] = wide[("mAP50", "test")].rank(ascending=False).astype(int)
    t.to_csv(RESULTS / "supp_table3.csv", index=False)
    cols = ["Config", "Params (M)", "GFLOPs", "Input", "Model FPS (A30, fwd)", "FPS (A30, end-to-end)", "Train-sub mAP50", "Val P", "Val R",
            "Val mAP50", "Test P", "Test R", "Test mAP50", "Test mAP50 95% CI", "Train-Val mAP50 gap", "Val-Test mAP50 gap"]
    md = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(v) for v in row) + " |" for row in t[cols].itertuples(index=False)]
    (RESULTS / "supp_table3.md").write_text("\n".join(md) + "\n")
    print("\n== Supp Table 3 ==\n", t[cols].to_string(index=False))

    # ---------------- E4 figure ----------------
    col = dict(zip(ORDER, ["#4c72b0", "#55a868", "#c44e52", "#8172b2", "#ccb974"]))
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.3))
    for c in ORDER:
        d = curves[curves.cfg == c]
        ax[0].plot(d.epoch.to_numpy(), d.mAP50.to_numpy(), color=col[c], lw=2.2 if c == REF else 1.2, label=LABEL[c])
    ax[0].set(xlabel="Epoch", ylabel="Validation mAP@0.5", title="a  Validation mAP during training")
    ax[0].legend(frameon=False, fontsize=8)
    x = np.arange(len(ORDER)); bw = 0.26
    for k, (s, nm) in enumerate((("train_sub", "Train subset"), ("val", "Validation"), ("test", "Test (held-out datasets)"))):
        vals = wide[("mAP50", s)].values
        ax[1].bar(x + (k - 1) * bw, vals, bw, label=nm, color=["#9ecae1", "#3182bd", "#de2d26"][k])
    ax[1].errorbar(x + bw, pt, yerr=[pt - ci[0], ci[1] - pt], fmt="none", ecolor="k", capsize=2, lw=0.8)
    ax[1].set_xticks(x, [LABEL[c].replace("YOLOv7-", "") for c in ORDER])
    ax[1].set(ylabel="mAP@0.5", title="b  Train / val / test", ylim=(0, 1))
    ax[1].legend(frameon=False, fontsize=8)
    for i, c in enumerate(ORDER):
        fx = 1000 / bench.loc[c, "fwd_ms_median"]
        ax[2].errorbar(fx, pt[i], yerr=[[pt[i] - ci[0][i]], [ci[1][i] - pt[i]]], fmt="o",
                       color=col[c], ms=9 if c == REF else 6, capsize=3)
        ax[2].annotate(LABEL[c], (fx, pt[i]), xytext=(5, 4), textcoords="offset points", fontsize=8)
    ax[2].set(xlabel="Model throughput (micrographs/s, A30, fp16, batch 1)", ylabel="Test mAP@0.5 (95% CI)", title="c  Accuracy vs speed")
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(RESULTS / f"fig_backbone.{ext}", dpi=300)
    print("\nWrote", RESULTS / "supp_table3.csv", RESULTS / "fig_backbone.png")


if __name__ == "__main__":
    main()
