#!/usr/bin/env python3
"""Collect timings.json files into results/timings.csv and results/summary.md."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def load_timings(root: Path) -> list[dict]:
    rows = []
    for path in sorted(root.rglob("timings.json")):
        rec = json.loads(path.read_text())
        rec["_path"] = str(path.relative_to(root))
        rec["_ok"] = is_ok(rec)
        rows.append(rec)
    return rows


def is_ok(rec: dict) -> bool:
    wall = rec.get("wall_seconds")
    if wall is None or float(wall) <= 0:
        return False
    stages = rec.get("stages") or []
    if not stages:
        return False
    return all(int(s.get("rc") or 0) == 0 for s in stages)


def fail_reason(rec: dict) -> str:
    stages = rec.get("stages") or []
    bads = [s for s in stages if int(s.get("rc") or 0) != 0]
    if bads:
        names = ", ".join(str(s.get("stage")) for s in bads)
        rc = int(bads[0].get("rc") or 0)
        if rc == 137:
            return f"OOM killed rc=137 ({names})"
        return f"stage rc!=0 ({names})"
    if not stages:
        return "no timed stages (timeout or killed before command finished)"
    if not rec.get("wall_seconds"):
        return "wall_seconds=0"
    return "failed"


def fmt_s(val) -> str:
    if val is None:
        return ""
    return f"{float(val):.2f}"


def fmt_r(val) -> str:
    if val is None:
        return ""
    return f"{float(val):.4f}"


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def pick_rate(rec: dict, n_mics: int) -> float | None:
    wall = rec.get("wall_seconds")
    if wall and float(wall) > 0 and n_mics:
        return n_mics / float(wall)
    return rec.get("micrographs_per_second")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="compute_ablation root",
    )
    args = parser.parse_args()
    root = Path(args.root)
    results = root / "results"
    results.mkdir(parents=True, exist_ok=True)
    rows = load_timings(root)
    ok_rows = [r for r in rows if r["_ok"]]
    bad_rows = [r for r in rows if not r["_ok"]]
    n_mics = 2484
    for rec in ok_rows:
        if rec.get("n_micrographs") and rec.get("stage") in {"detect", "denoise"}:
            n_mics = int(rec["n_micrographs"])
            break

    csv_path = results / "timings.csv"
    fieldnames = [
        "ok",
        "experiment",
        "method",
        "stage",
        "gpus",
        "cpus",
        "n_micrographs",
        "wall_seconds",
        "micrographs_per_second",
        "partinet_log_rate",
        "partinet_log_seconds",
        "slurm_job_id",
        "hostname",
        "path",
    ]
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for rec in rows:
            w.writerow(
                {
                    "ok": rec["_ok"],
                    "experiment": rec.get("experiment"),
                    "method": rec.get("method"),
                    "stage": rec.get("stage"),
                    "gpus": rec.get("gpus"),
                    "cpus": rec.get("cpus"),
                    "n_micrographs": rec.get("n_micrographs"),
                    "wall_seconds": rec.get("wall_seconds"),
                    "micrographs_per_second": rec.get("micrographs_per_second"),
                    "partinet_log_rate": rec.get("partinet_log_rate"),
                    "partinet_log_seconds": rec.get("partinet_log_seconds"),
                    "slurm_job_id": rec.get("slurm_job_id"),
                    "hostname": rec.get("hostname"),
                    "path": rec.get("_path"),
                }
            )

    lines = [
        "# Compute ablation timings",
        "",
        f"Successful runs: **{len(ok_rows)}**. Failed/empty timings.json: **{len(bad_rows)}**. Full dump: `timings.csv`.",
        f"Micrographs (denoise/detect): **{n_mics}**.",
        "",
        "Topaz extract and denoise use a **single device**; experiment 1 does not sweep 2–4 GPUs for Topaz.",
        "Main tables include only jobs with `wall_seconds > 0` and stage `rc == 0`.",
        "",
        "## Experiment 1 — raw micrographs (GPU)",
        "",
    ]

    exp1 = [r for r in ok_rows if r.get("experiment") == "exp1_raw_gpu"]
    e1_rows = []
    for rec in sorted(exp1, key=lambda r: (str(r.get("method")), int(r.get("gpus") or 0))):
        e1_rows.append(
            [
                str(rec.get("method")),
                str(rec.get("gpus")),
                fmt_s(rec.get("wall_seconds")),
                fmt_r(pick_rate(rec, int(rec.get("n_micrographs") or n_mics))),
                fmt_r(rec.get("partinet_log_rate")),
                fmt_s(rec.get("partinet_log_seconds")),
            ]
        )
    lines += [
        md_table(
            [
                "method",
                "GPUs",
                "wall_s",
                "mics/s",
                "PartiNet detect.log mics/s",
                "PartiNet detect.log s",
            ],
            e1_rows,
        ),
        "",
        "crYOLO does not speed up from 1 to 4 GPUs on this dataset. "
        "Topaz GPU wall time is preprocess + extract "
        "(preprocess from job 29906695; extract from 29929672 after skipping a completed `processed/`). "
        "CryoTransformer and CryoSegNet are 1 GPU only; denoising is inside detection.",
        "",
        "## Experiment 4 — raw micrographs (CPU)",
        "",
    ]

    exp4 = [r for r in ok_rows if r.get("experiment") == "exp4_raw_cpu"]
    e4_rows = []
    for rec in sorted(exp4, key=lambda r: (str(r.get("method")), int(r.get("cpus") or 0))):
        e4_rows.append(
            [
                str(rec.get("method")),
                str(rec.get("cpus")),
                fmt_s(rec.get("wall_seconds")),
                fmt_r(pick_rate(rec, int(rec.get("n_micrographs") or n_mics))),
                fmt_r(rec.get("partinet_log_rate")),
                fmt_s(rec.get("partinet_log_seconds")),
            ]
        )
    lines += [
        md_table(
            [
                "method",
                "CPUs",
                "wall_s",
                "mics/s",
                "PartiNet detect.log mics/s",
                "PartiNet detect.log s",
            ],
            e4_rows,
        ),
        "",
        "crYOLO CPU does not scale; 64 CPUs is much slower. "
        "Topaz CPU preprocess timed out at 48h on `regular` "
        "(partial downsampled mrcs: 8/16/32/64 CPUs wrote 1171/428/1101/192 of 2484).",
        "",
        "## Experiment 2 — pretrained denoiser + pick (1 GPU, PartiNet denoise on 16 CPU)",
        "",
        "Total = denoise + detect when both succeeded. Micrographs/s uses total wall time and the full micrograph count.",
        "",
    ]

    def ok_stage(exp: str, method: str, stage: str) -> dict | None:
        matches = [
            r
            for r in ok_rows
            if r.get("experiment") == exp and r.get("method") == method and r.get("stage") == stage
        ]
        return matches[-1] if matches else None

    def combine(exp: str, methods: list[str], include_train: bool) -> list[list[str]]:
        out = []
        for method in methods:
            denoise = ok_stage(exp, method, "denoise")
            detect = ok_stage(exp, method, "detect")
            train = ok_stage(exp, method, "train")
            even_odd = ok_stage(exp, method, "even_odd")
            if include_train:
                if not any([denoise, detect, train, even_odd]):
                    continue
            elif not any([denoise, detect]):
                continue
            train_s = 0.0
            if include_train:
                if even_odd:
                    train_s += float(even_odd.get("wall_seconds") or 0)
                if train:
                    train_s += float(train.get("wall_seconds") or 0)
            denoise_s = float(denoise.get("wall_seconds") or 0) if denoise else None
            detect_s = float(detect.get("wall_seconds") or 0) if detect else None
            parts = []
            if include_train:
                parts.append(train_s)
            if denoise_s is not None:
                parts.append(denoise_s)
            if detect_s is not None:
                parts.append(detect_s)
            total = sum(parts) if parts else None
            n = n_mics
            pipeline_s = (denoise_s or 0) + (detect_s or 0)
            mics_total = n / pipeline_s if pipeline_s else None
            row = [method]
            if include_train:
                row.append(fmt_s(train_s) if train_s else "")
            row += [
                fmt_s(denoise_s),
                fmt_s(detect_s),
                fmt_s(total),
                fmt_r(mics_total),
                fmt_r(n / denoise_s if denoise_s else None),
                fmt_r(n / detect_s if detect_s else None),
                fmt_r(detect.get("partinet_log_rate") if detect else None),
            ]
            out.append(row)
        return out

    e2_headers = [
        "method",
        "denoise_s",
        "detect_s",
        "total_s",
        "mics/s total",
        "mics/s denoise",
        "mics/s detect",
        "PartiNet detect.log mics/s",
    ]
    lines += [
        md_table(e2_headers, combine("exp2_pretrained_denoise", ["partinet", "cryolo", "topaz"], False)),
        "",
        "crYOLO detect on JANNI-denoised micrographs found 0 particles at `-t 0.01` (compute wall time only).",
        "CryoTransformer and CryoSegNet are not listed above: denoising is inside detection, so there is no separate denoise_s. "
        "Their Exp1 detect wall time is the integrated denoise+pick time (see Experiment 1).",
        "",
        "## Experiment 3 — trained denoiser + pick (PartiNet skipped)",
        "",
        "Total = train (including Topaz even/odd prep) + denoise + detect when those stages succeeded.",
        "JANNI/Topaz denoisers trained on 50 movies; denoise/detect run on the full micrograph set.",
        "",
    ]
    e3_headers = [
        "method",
        "train_s",
        "denoise_s",
        "detect_s",
        "total_s",
        "mics/s total",
        "mics/s denoise",
        "mics/s detect",
        "PartiNet detect.log mics/s",
    ]
    lines += [
        md_table(e3_headers, combine("exp3_trained_denoise", ["cryolo", "topaz"], True)),
        "",
        "crYOLO detect on trained-JANNI denoised micrographs found 0 particles at `-t 0.01` (compute wall time only).",
        "",
        "## Incomplete / failed",
        "",
    ]
    fail_rows = []
    for rec in sorted(
        bad_rows,
        key=lambda r: (
            str(r.get("experiment")),
            str(r.get("method")),
            int(r.get("cpus") or 0),
            str(r.get("_path")),
        ),
    ):
        fail_rows.append(
            [
                str(rec.get("experiment")),
                str(rec.get("method")),
                str(rec.get("stage")),
                str(rec.get("gpus")),
                str(rec.get("cpus")),
                str(rec.get("slurm_job_id") or ""),
                fail_reason(rec),
                str(rec.get("_path")),
            ]
        )
    lines += [
        md_table(
            ["experiment", "method", "stage", "GPUs", "CPUs", "job", "reason", "path"],
            fail_rows,
        ),
        "",
        "Remaining failures: Exp4 Topaz CPU on `long` still running / unfinished "
        "(earlier `regular` 48h timeouts left empty timings). "
        "crYOLO predict on JANNI-denoised micrographs completed with **0 particles** at `-t 0.01` "
        "(compute wall time is valid; picking is not).",
        "",
        "## Notes",
        "",
        "- Wall times are summed from `stages.jsonl` in each run directory.",
        "- PartiNet `detect.log` rate is the tool-reported throughput (excludes some startup).",
        "- Topaz detect wall time includes `preprocess` and `extract`.",
        "- Exp2/3 crYOLO detect used the JANNI general model on denoised MRC input.",
        "",
    ]

    summary_path = results / "summary.md"
    summary_path.write_text("\n".join(lines) + "\n")
    print(f"wrote {csv_path} ({len(rows)} rows, {len(ok_rows)} ok)")
    print(f"wrote {summary_path}")


if __name__ == "__main__":
    main()
