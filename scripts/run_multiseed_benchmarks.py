#!/usr/bin/env python3
"""Multi-seed statistical benchmarks with Wilson 95% CIs, optical/print transforms,
and a uniform scale x ECC sweep.

All degradation results are strictly labelled ``Simulated`` — no physical or
smartphone captures are performed or claimed.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import platform
import sys
import time
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xqr.decoder import decode_image
from xqr.encoder import encode_payload
from xqr.simulation import (
    apply_bayer_demosaic,
    apply_cmyk_gamut,
    apply_gaussian_noise,
    apply_jpeg,
    apply_motion_blur,
    apply_simulated_camera,
)

RESULTS_DIR = ROOT / "benchmarks" / "results" / "raw" / "simulation"
GRAPHS_DIR = ROOT / "benchmarks" / "graphs"


def wilson_ci_95(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Exact Wilson score 95% confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _degrade(img: np.ndarray, condition: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    angle = float(rng.uniform(0.0, 180.0))
    if condition == "camera_mild":
        return apply_simulated_camera(img, "mild", seed=seed)
    if condition == "camera_moderate":
        return apply_simulated_camera(img, "moderate", seed=seed)
    if condition == "camera_severe":
        return apply_simulated_camera(img, "severe", seed=seed)
    if condition == "bayer_jpeg_q75":
        out = apply_bayer_demosaic(img, pattern="RGGB")
        out = apply_gaussian_noise(out, 4.0, seed=seed + 11)
        return apply_jpeg(out, 75, subsampling=2)
    if condition == "cmyk_cam_mild":
        out = apply_cmyk_gamut(img, ink_limit=0.88, desaturate=0.12)
        return apply_simulated_camera(out, "mild", seed=seed + 23)
    if condition == "motion_blur_3":
        out = apply_motion_blur(img, length=3, angle_deg=angle)
        return apply_gaussian_noise(out, 3.0, seed=seed + 37)
    if condition == "motion_blur_5":
        out = apply_motion_blur(img, length=5, angle_deg=angle)
        return apply_gaussian_noise(out, 3.0, seed=seed + 53)
    raise ValueError(f"unknown condition: {condition}")


def _summarize(trials: list[dict[str, Any]], group_keys: tuple[str, ...]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in trials:
        key = tuple(row[k] for k in group_keys)
        groups.setdefault(key, []).append(row)

    summary: list[dict[str, Any]] = []
    for key, items in groups.items():
        n = len(items)
        ok = sum(1 for r in items if r["success"])
        lo, hi = wilson_ci_95(ok, n)
        sers = np.array([r["ser"] for r in items if r["ser"] >= 0.0], dtype=np.float64)
        ms = np.array([r["decode_ms"] for r in items], dtype=np.float64)
        rec: dict[str, Any] = {"label": "Simulated"}
        for k, v in zip(group_keys, key):
            rec[k] = v
        rec.update(
            {
                "n_trials": n,
                "n_pass": ok,
                "pass_rate": round(ok / n, 4),
                "ci95_low": round(lo, 4),
                "ci95_high": round(hi, 4),
                "ser_mean": round(float(sers.mean()), 6) if len(sers) else -1.0,
                "ser_sd": round(float(sers.std(ddof=1)), 6) if len(sers) > 1 else 0.0,
                "ser_median": round(float(np.median(sers)), 6) if len(sers) else -1.0,
                "decode_ms_mean": round(float(ms.mean()), 2),
                "decode_ms_sd": round(float(ms.std(ddof=1)), 2) if len(ms) > 1 else 0.0,
            }
        )
        summary.append(rec)
    return summary


def run_multiseed(n_seeds: int = 20) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    configs = [
        ("gray_n4_e15_6k", "grayscale", 4, "print", 15, 6, 6000),
        ("gray_n6_e15_8k", "grayscale", 6, "print", 15, 6, 8192),
        ("color_n6_print_e15_8k", "color", 6, "print", 15, 6, 8192),
        ("color_n8_print_e25_8k", "color", 8, "print", 25, 6, 8192),
        ("color_n8_maxsep_e25_8k", "color", 8, "maxsep", 25, 6, 8192),
    ]
    conditions = [
        "camera_mild",
        "camera_moderate",
        "camera_severe",
        "bayer_jpeg_q75",
        "cmyk_cam_mild",
        "motion_blur_3",
        "motion_blur_5",
    ]
    trials: list[dict[str, Any]] = []
    # Pre-encode one symbol per config with a deterministic random payload,
    # then apply n_seeds independent random degradations per condition.
    encoded = []
    for cid, kind, states, fam, ecc, scale, plen in configs:
        rng = np.random.default_rng(5000 + len(encoded))
        payload = rng.integers(0, 256, size=plen, dtype=np.uint8).tobytes()
        sym = encode_payload(
            payload,
            states=states,
            kind=kind,
            ecc_pct=ecc,
            compression="none",
            color_family=fam,
            scale=scale,
        )
        encoded.append((cid, sym))

    total = len(encoded) * len(conditions) * n_seeds
    done = 0
    for cid, sym in encoded:
        for cond in conditions:
            for s in range(n_seeds):
                seed = 10000 + s * 101
                degraded = _degrade(sym.image, cond, seed)
                res = decode_image(degraded, truth=sym)
                ok = bool(res.success and res.payload == sym.payload)
                rs = res.stats.get("rs", {})
                trials.append(
                    {
                        "label": "Simulated",
                        "config": cid,
                        "kind": sym.kind,
                        "states": sym.states,
                        "color_family": sym.color_family if sym.kind == "color" else "none",
                        "ecc_pct": sym.ecc_pct,
                        "scale": sym.scale,
                        "payload_bytes": len(sym.payload),
                        "condition": cond,
                        "seed": seed,
                        "success": ok,
                        "ser": round(float(res.stats.get("symbol_error_rate", -1.0)), 6),
                        "rs_failed_blocks": int(rs.get("failed_blocks", -1)),
                        "rs_corrected_bytes": int(rs.get("total_corrected_bytes", -1)),
                        "decode_ms": round(res.decode_time_ms, 2),
                        "error": res.error or "",
                    }
                )
                done += 1
        print(f"  multiseed progress: {cid} done ({done}/{total})", flush=True)

    summary = _summarize(trials, ("config", "kind", "states", "color_family", "ecc_pct", "payload_bytes", "condition"))
    write_csv(RESULTS_DIR / "multiseed_trials.csv", trials)
    write_csv(RESULTS_DIR / "multiseed_summary.csv", summary)
    write_json(RESULTS_DIR / "multiseed_summary.json", summary)
    return trials, summary


def run_scale_ecc_sweep(n_seeds: int = 10) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Uniform 6,000 B incompressible payload across scale x ECC under camera_moderate."""
    configs = [
        ("gray_n6", "grayscale", 6, "print"),
        ("color_n6_print", "color", 6, "print"),
        ("color_n8_print", "color", 8, "print"),
        ("color_n8_maxsep", "color", 8, "maxsep"),
    ]
    scales = (3, 4, 5, 6, 8)
    ecc_levels = (15, 25)
    payload_bytes = 6000
    rng = np.random.default_rng(7777)
    payload = rng.integers(0, 256, size=payload_bytes, dtype=np.uint8).tobytes()

    trials: list[dict[str, Any]] = []
    for cid, kind, states, fam in configs:
        for ecc in ecc_levels:
            for scale in scales:
                sym = encode_payload(
                    payload,
                    states=states,
                    kind=kind,
                    ecc_pct=ecc,
                    compression="none",
                    color_family=fam,
                    scale=scale,
                )
                for s in range(n_seeds):
                    seed = 20000 + s * 131
                    degraded = apply_simulated_camera(sym.image, "moderate", seed=seed)
                    res = decode_image(degraded, truth=sym)
                    ok = bool(res.success and res.payload == payload)
                    trials.append(
                        {
                            "label": "Simulated",
                            "config": cid,
                            "kind": kind,
                            "states": states,
                            "color_family": fam if kind == "color" else "none",
                            "ecc_pct": ecc,
                            "scale": scale,
                            "payload_bytes": payload_bytes,
                            "condition": "camera_moderate",
                            "seed": seed,
                            "success": ok,
                            "ser": round(float(res.stats.get("symbol_error_rate", -1.0)), 6),
                            "decode_ms": round(res.decode_time_ms, 2),
                            "error": res.error or "",
                        }
                    )
        print(f"  scale x ECC progress: {cid} done", flush=True)

    summary = _summarize(trials, ("config", "kind", "states", "color_family", "ecc_pct", "scale"))
    write_csv(RESULTS_DIR / "scale_ecc_trials.csv", trials)
    write_csv(RESULTS_DIR / "scale_ecc_summary.csv", summary)
    write_json(RESULTS_DIR / "scale_ecc_summary.json", summary)
    return trials, summary


def make_charts(ms_summary: list[dict[str, Any]], se_summary: list[dict[str, Any]]) -> None:
    plt.rcParams.update({"figure.dpi": 150, "font.size": 8.5})

    # 1. Multi-seed pass rates with Wilson 95% CIs
    cond_order = [
        "camera_mild",
        "camera_moderate",
        "camera_severe",
        "bayer_jpeg_q75",
        "cmyk_cam_mild",
        "motion_blur_3",
        "motion_blur_5",
    ]
    cfg_order = [
        ("gray_n4_e15_6k", "gray N=4 @15% (6k)"),
        ("gray_n6_e15_8k", "gray N=6 @15% (8k)"),
        ("color_n6_print_e15_8k", "color N=6 print @15% (8k)"),
        ("color_n8_print_e25_8k", "color N=8 print @25% (8k)"),
        ("color_n8_maxsep_e25_8k", "color N=8 maxsep @25% (8k)"),
    ]
    lookup = {(r["config"], r["condition"]): r for r in ms_summary}

    x = np.arange(len(cond_order))
    w = 0.16
    fig, ax = plt.subplots(figsize=(12.0, 5.2))
    palette = ["#6b7280", "#0284c7", "#059669", "#2563eb", "#7c3aed"]
    for i, ((cid, label), col) in enumerate(zip(cfg_order, palette)):
        rates = np.array([lookup[(cid, c)]["pass_rate"] * 100.0 for c in cond_order])
        lo = np.array([lookup[(cid, c)]["ci95_low"] * 100.0 for c in cond_order])
        hi = np.array([lookup[(cid, c)]["ci95_high"] * 100.0 for c in cond_order])
        yerr = np.vstack([rates - lo, hi - rates])
        ax.bar(
            x + (i - 2) * w,
            rates,
            width=w,
            color=col,
            label=label,
            yerr=yerr,
            capsize=2.5,
            error_kw={"elinewidth": 0.9, "ecolor": "#111827"},
        )
    ax.set_xticks(x)
    ax.set_xticklabels(cond_order, rotation=18, ha="right")
    ax.set_ylim(0, 108)
    ax.set_ylabel("Exact recovery pass rate (%) with Wilson 95% CI")
    ax.set_title("Multi-Seed Recovery Rates (n=20 seeds/condition) [Simulated]")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(ncol=3, fontsize=7.5, loc="lower left")
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "multiseed_pass_rates_ci.png")
    plt.close(fig)

    # 2. Mean SER (log scale) across conditions
    fig, ax = plt.subplots(figsize=(11.5, 4.8))
    markers = ["s", "^", "o", "D", "v"]
    for (cid, label), col, mk in zip(cfg_order, palette, markers):
        sers = [max(lookup[(cid, c)]["ser_mean"], 1e-5) for c in cond_order]
        ax.plot(x, sers, marker=mk, linewidth=1.8, color=col, label=label)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(cond_order, rotation=18, ha="right")
    ax.set_ylabel("Mean Symbol Error Rate (log scale, floor 1e-5)")
    ax.set_title("Mean Symbol Error Rate Across n=20 Seeds [Simulated]")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(ncol=2, fontsize=7.5)
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "multiseed_ser_curves.png")
    plt.close(fig)

    # 3. Scale x ECC heatmaps (2x2 facets)
    se_lookup = {(r["config"], r["ecc_pct"], r["scale"]): r for r in se_summary}
    scales = [3, 4, 5, 6, 8]
    eccs = [15, 25]
    se_cfgs = [
        ("gray_n6", "Grayscale N=6"),
        ("color_n6_print", "Colour N=6 (print)"),
        ("color_n8_print", "Colour N=8 (print)"),
        ("color_n8_maxsep", "Colour N=8 (maxsep)"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 5.8), sharex=True, sharey=True)
    for ax, (cid, title) in zip(axes.flat, se_cfgs):
        mat = np.zeros((len(eccs), len(scales)), dtype=float)
        for i, ecc in enumerate(eccs):
            for j, sc in enumerate(scales):
                mat[i, j] = se_lookup[(cid, ecc, sc)]["pass_rate"] * 100.0
        ax.imshow(mat, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
        ax.set_title(title)
        ax.set_xticks(range(len(scales)))
        ax.set_xticklabels([f"{s} px" for s in scales])
        ax.set_yticks(range(len(eccs)))
        ax.set_yticklabels([f"{e}%" for e in eccs])
        for i in range(len(eccs)):
            for j in range(len(scales)):
                r = se_lookup[(cid, eccs[i], scales[j])]
                ax.text(
                    j,
                    i,
                    f"{int(round(mat[i, j]))}%\n({r['n_pass']}/{r['n_trials']})",
                    ha="center",
                    va="center",
                    fontsize=7.5,
                    fontweight="bold",
                    color="#111827",
                )
    fig.supxlabel("Module render scale (px/module)")
    fig.supylabel("Reed-Solomon ECC overhead (%)")
    fig.suptitle("Scale x ECC Pass Rate Under Moderate Simulated Camera (6,000 B, n=10/cell) [Simulated]")
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "scale_ecc_heatmap.png")
    plt.close(fig)


def write_report(
    ms_summary: list[dict[str, Any]],
    se_summary: list[dict[str, Any]],
    runtime_s: float,
    n_seeds_ms: int,
    n_seeds_se: int,
) -> None:
    lines = [
        "# Multi-Seed Statistical Benchmark Report",
        "",
        f"> Generated `{dt.datetime.now(dt.timezone.utc).isoformat()}` in `{runtime_s:.1f} s` on `{platform.platform()}` (Python `{sys.version.split()[0]}`).",
        "> **Label**: Strictly **`Simulated`**. Zero physical or smartphone captures were performed.",
        "",
        f"## 1. Multi-Seed Degradation Matrix (`n = {n_seeds_ms}` seeds/cell, Wilson 95% CI)",
        "",
        "Source: [`multiseed_summary.csv`](multiseed_summary.csv), raw trials: [`multiseed_trials.csv`](multiseed_trials.csv).",
        "Charts: [`multiseed_pass_rates_ci.png`](../graphs/multiseed_pass_rates_ci.png), [`multiseed_ser_curves.png`](../graphs/multiseed_ser_curves.png).",
        "",
        "| Config | Payload | Condition | Pass (`k/n`) | Pass rate | Wilson 95% CI | Mean SER ± SD | Mean decode (ms) |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for r in ms_summary:
        lines.append(
            f"| `{r['config']}` | {r['payload_bytes']:,} B | `{r['condition']}` | "
            f"{r['n_pass']}/{r['n_trials']} | {r['pass_rate']*100:.1f}% | "
            f"[{r['ci95_low']*100:.1f}%, {r['ci95_high']*100:.1f}%] | "
            f"{r['ser_mean']:.5f} ± {r['ser_sd']:.5f} | {r['decode_ms_mean']:.1f} |"
        )

    lines.extend(
        [
            "",
            f"## 2. Uniform `scale × ECC` Sweep (`n = {n_seeds_se}` seeds/cell, 6,000 B incompressible, `camera_moderate`)",
            "",
            "Source: [`scale_ecc_summary.csv`](scale_ecc_summary.csv), raw trials: [`scale_ecc_trials.csv`](scale_ecc_trials.csv).",
            "Chart: [`scale_ecc_heatmap.png`](../graphs/scale_ecc_heatmap.png).",
            "",
            "| Config | ECC | Scale | Pass (`k/n`) | Pass rate | Wilson 95% CI | Mean SER ± SD |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in se_summary:
        lines.append(
            f"| `{r['config']}` | {r['ecc_pct']}% | {r['scale']} px | "
            f"{r['n_pass']}/{r['n_trials']} | {r['pass_rate']*100:.1f}% | "
            f"[{r['ci95_low']*100:.1f}%, {r['ci95_high']*100:.1f}%] | "
            f"{r['ser_mean']:.5f} ± {r['ser_sd']:.5f} |"
        )

    (RESULTS_DIR / "MULTISEED_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    n_ms = 20
    n_se = 10
    print(f"[1/3] Running multi-seed benchmark (n={n_ms} seeds/cell)...", flush=True)
    _, ms_summary = run_multiseed(n_seeds=n_ms)

    print(f"[2/3] Running scale x ECC sweep (n={n_se} seeds/cell)...", flush=True)
    _, se_summary = run_scale_ecc_sweep(n_seeds=n_se)

    print("[3/3] Generating CI charts and report...", flush=True)
    make_charts(ms_summary, se_summary)
    runtime_s = time.perf_counter() - t0
    write_report(ms_summary, se_summary, runtime_s, n_ms, n_se)

    print(f"Done in {runtime_s:.1f} s -> benchmarks/results/MULTISEED_REPORT.md")


if __name__ == "__main__":
    main()
