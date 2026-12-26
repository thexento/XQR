#!/usr/bin/env python3
"""Head-to-head benchmark: official Fraunhofer SIT JAB Code 2.0.0 (ISO/IEC 23634)
vs XQR (177x177, color N=8) under identical software camera degradations.

Evidence labels:
  - Capacity table: ``Theoretical`` / ``Digitally tested`` (measured with jabcodeWriter)
  - Degradation trials: ``Simulated`` (seeded software degradations; NO smartphone photos)

Usage:
  .venv/bin/python scripts/run_jabcode_benchmark.py \\
      --jab-writer /tmp/jabcode_build/src/jabcodeWriter/bin/jabcodeWriter \\
      --jab-reader /tmp/jabcode_build/src/jabcodeReader/bin/jabcodeReader
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
from PIL import Image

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
    apply_motion_blur,
    apply_simulated_camera,
)

RESULTS_DIR = ROOT / "benchmarks" / "results" / "raw" / "simulation"
GRAPHS_DIR = ROOT / "benchmarks" / "graphs"

# Exact LDPC code rates from Fraunhofer SIT jabcode src/jabcode/encoder.h
JAB_CODE_RATES = {
    1: 0.63,
    2: 0.57,
    3: 0.55,
    4: 0.50,
    5: 0.43,
    6: 0.34,
    7: 0.25,
    8: 0.20,
    9: 0.17,
    10: 0.14,
}


def wilson_ci_95(ok: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = ok / n
    d = 1.0 + (z * z) / n
    c = (p + (z * z) / (2.0 * n)) / d
    h = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _degrade(img: np.ndarray, condition: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    angle = float(rng.uniform(0.0, 180.0))
    if condition == "clean":
        return img.copy()
    if condition == "camera_mild":
        return apply_simulated_camera(img, "mild", seed=seed)
    if condition == "camera_moderate":
        return apply_simulated_camera(img, "moderate", seed=seed)
    if condition == "camera_severe":
        return apply_simulated_camera(img, "severe", seed=seed)
    if condition == "bayer_jpeg_q75":
        out = apply_bayer_demosaic(img, pattern="RGGB")
        out = apply_gaussian_noise(out, 4.0, seed=seed + 11)
        from xqr.simulation import apply_jpeg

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


def measure_jab_1sym_capacity(writer: str) -> list[dict[str, Any]]:
    rng = np.random.default_rng(42)
    data = rng.integers(0, 256, size=8192, dtype=np.uint8).tobytes()
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        for ecc in range(1, 11):
            lo, hi = 100, 8192
            best = 0
            side_mods = 0
            while lo <= hi:
                mid = (lo + hi) // 2
                inf = os.path.join(td, "in.bin")
                outp = os.path.join(td, "out.png")
                with open(inf, "wb") as f:
                    f.write(data[:mid])
                if os.path.exists(outp):
                    os.unlink(outp)
                r = subprocess.run(
                    [writer, "--input-file", inf, "--output", outp, "--color-number", "8", "--ecc-level", str(ecc), "--module-size", "4"],
                    capture_output=True,
                )
                if r.returncode == 0 and os.path.exists(outp):
                    best = mid
                    with Image.open(outp) as im:
                        side_mods = im.size[0] // 4
                    lo = mid + 1
                else:
                    hi = mid - 1
            rate = JAB_CODE_RATES[ecc]
            rows.append(
                {
                    "label": "Digitally tested",
                    "ecc_level": ecc,
                    "ldpc_code_rate": rate,
                    "parity_pct_approx": round((1.0 - rate) * 100.0, 1),
                    "max_1sym_random_bytes": best,
                    "side_modules": side_mods,
                    "total_modules": side_mods * side_mods,
                    "bytes_per_module": round(best / (side_mods * side_mods), 4) if side_mods else 0.0,
                    "fits_8kib_1sym": best >= 8192,
                }
            )
    return rows


def render_jab_padded(
    writer: str, payload: bytes, *, ecc_level: int, two_symbols: bool, module_size: int, td: str, tag: str
) -> np.ndarray:
    inf = os.path.join(td, f"{tag}.bin")
    raw_png = os.path.join(td, f"{tag}.png")
    with open(inf, "wb") as f:
        f.write(payload)
    cmd = [
        writer,
        "--input-file", inf,
        "--output", raw_png,
        "--color-number", "8",
        "--module-size", str(module_size),
    ]
    if two_symbols:
        cmd += [
            "--symbol-number", "2",
            "--symbol-position", "0", "3",
            "--symbol-version", "32", "32", "32", "32",
            "--ecc-level", str(ecc_level), str(ecc_level),
        ]
    else:
        cmd += ["--ecc-level", str(ecc_level)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(raw_png):
        raise RuntimeError(f"jabcodeWriter failed for {tag}: {r.stdout} {r.stderr}")
    arr = np.array(Image.open(raw_png).convert("RGB"))
    q = 4 * module_size
    pad = np.full((arr.shape[0] + 2 * q, arr.shape[1] + 2 * q, 3), 255, dtype=np.uint8)
    pad[q:-q, q:-q] = arr
    return pad


def decode_jab(reader: str, img: np.ndarray, expected: bytes, td: str, tag: str) -> tuple[bool, float]:
    inp = os.path.join(td, f"{tag}.png")
    outp = os.path.join(td, f"{tag}.bin")
    Image.fromarray(img).save(inp)
    t0 = time.perf_counter()
    try:
        r = subprocess.run([reader, inp, "--output", outp], capture_output=True, text=True, timeout=20)
        ms = (time.perf_counter() - t0) * 1000.0
        ok = r.returncode == 0 and os.path.exists(outp) and Path(outp).read_bytes() == expected
        return ok, ms
    except subprocess.TimeoutExpired:
        return False, (time.perf_counter() - t0) * 1000.0
    finally:
        for p in (inp, outp):
            if os.path.exists(p):
                os.unlink(p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jab-writer", required=True)
    ap.add_argument("--jab-reader", required=True)
    ap.add_argument("--n-seeds", type=int, default=20)
    ap.add_argument("--module-size", type=int, default=6)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)

    print("1) Measuring exact single-symbol JAB Code capacities (ECC 1..10)...")
    cap_rows = measure_jab_1sym_capacity(args.jab_writer)
    for r in cap_rows:
        print(f"   ECC={r['ecc_level']:2d} (rate {r['ldpc_code_rate']:.2f}, ~{r['parity_pct_approx']:4.1f}% parity): "
              f"{r['max_1sym_random_bytes']:5d} B in {r['side_modules']}x{r['side_modules']} "
              f"({r['bytes_per_module']:.4f} B/mod, fits_8k={r['fits_8kib_1sym']})")

    cap_csv = RESULTS_DIR / "jabcode_capacity.csv"
    with cap_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cap_rows[0].keys()))
        w.writeheader()
        w.writerows(cap_rows)

    conditions = [
        "clean",
        "camera_mild",
        "camera_moderate",
        "camera_severe",
        "bayer_jpeg_q75",
        "cmyk_cam_mild",
        "motion_blur_3",
        "motion_blur_5",
    ]

    # Shared deterministic payloads
    payload_8k = (ROOT / "benchmarks" / "datasets" / "payloads" / "sample_random_8k.bin").read_bytes()
    payload_4k = payload_8k[:4000]

    with tempfile.TemporaryDirectory() as td:
        configs: list[dict[str, Any]] = [
            {
                "id": "jab_1sym_e1_4k",
                "system": "jabcode",
                "label_short": "JAB 1-sym E1\n(4 KB, 37% LDPC)",
                "payload": payload_4k,
                "payload_bytes": 4000,
                "parity_pct": 37,
                "symbols": 1,
                "img": render_jab_padded(args.jab_writer, payload_4k, ecc_level=1, two_symbols=False, module_size=args.module_size, td=td, tag="j1e1"),
            },
            {
                "id": "jab_1sym_e3_4k",
                "system": "jabcode",
                "label_short": "JAB 1-sym E3\n(4 KB, 45% LDPC)",
                "payload": payload_4k,
                "payload_bytes": 4000,
                "parity_pct": 45,
                "symbols": 1,
                "img": render_jab_padded(args.jab_writer, payload_4k, ecc_level=3, two_symbols=False, module_size=args.module_size, td=td, tag="j1e3"),
            },
            {
                "id": "jab_2sym_e1_8k",
                "system": "jabcode",
                "label_short": "JAB 2-sym E1\n(8 KiB, 37% LDPC)",
                "payload": payload_8k,
                "payload_bytes": 8192,
                "parity_pct": 37,
                "symbols": 2,
                "img": render_jab_padded(args.jab_writer, payload_8k, ecc_level=1, two_symbols=True, module_size=args.module_size, td=td, tag="j2e1"),
            },
            {
                "id": "jab_2sym_e3_8k",
                "system": "jabcode",
                "label_short": "JAB 2-sym E3\n(8 KiB, 45% LDPC)",
                "payload": payload_8k,
                "payload_bytes": 8192,
                "parity_pct": 45,
                "symbols": 2,
                "img": render_jab_padded(args.jab_writer, payload_8k, ecc_level=3, two_symbols=True, module_size=args.module_size, td=td, tag="j2e3"),
            },
        ]

        for cid, fam, ecc, short in [
            ("xqr_n8_print_e25_8k", "print", 25, "XQR N=8 print\n(8 KiB, 25% RS)"),
            ("xqr_n8_print_e27_8k", "print", 27, "XQR N=8 print\n(8 KiB, 27% RS)"),
            ("xqr_n8_maxsep_e25_8k", "maxsep", 25, "XQR N=8 maxsep\n(8 KiB, 25% RS)"),
        ]:
            sym = encode_payload(
                payload_8k,
                states=8,
                kind="color",
                ecc_pct=ecc,
                compression="none",
                color_family=fam,
                scale=args.module_size,
            )
            configs.append(
                {
                    "id": cid,
                    "system": "xqr",
                    "label_short": short,
                    "payload": payload_8k,
                    "payload_bytes": 8192,
                    "parity_pct": ecc,
                    "symbols": 1,
                    "sym": sym,
                    "img": sym.image,
                }
            )

        print(f"2) Running head-to-head Simulated trials ({len(configs)} configs x {len(conditions)} conds x {args.n_seeds} seeds)...")
        jobs: list[tuple[dict[str, Any], str, int]] = []
        for cfg in configs:
            for cond in conditions:
                seeds = [0] if cond == "clean" else [100 + s for s in range(args.n_seeds)]
                for sd in seeds:
                    jobs.append((cfg, cond, sd))

        def _run_one(item: tuple[dict[str, Any], str, int]) -> dict[str, Any]:
            cfg, cond, sd = item
            deg = _degrade(cfg["img"], cond, sd)
            tag = f"{cfg['id']}_{cond}_{sd}"
            if cfg["system"] == "jabcode":
                ok, ms = decode_jab(args.jab_reader, deg, cfg["payload"], td, tag)
                ser = -1.0
            else:
                res = decode_image(deg, truth=cfg["sym"], color_space="lab")
                ok = bool(res.success and res.payload == cfg["payload"])
                ms = float(res.decode_time_ms)
                ser = float(res.stats.get("symbol_error_rate", -1.0))
            return {
                "label": "Digitally tested" if cond == "clean" else "Simulated",
                "config_id": cfg["id"],
                "system": cfg["system"],
                "symbols": cfg["symbols"],
                "payload_bytes": cfg["payload_bytes"],
                "parity_pct": cfg["parity_pct"],
                "img_h": int(cfg["img"].shape[0]),
                "img_w": int(cfg["img"].shape[1]),
                "condition": cond,
                "seed": sd,
                "success": ok,
                "ser": round(ser, 6) if ser >= 0 else "",
                "decode_ms": round(ms, 1),
            }

        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            trials = list(ex.map(_run_one, jobs))
        print(f"   Completed {len(trials)} trials in {time.perf_counter() - t0:.1f}s")

    trials_csv = RESULTS_DIR / "jabcode_vs_xqr_trials.csv"
    with trials_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(trials[0].keys()))
        w.writeheader()
        w.writerows(trials)

    # Summarize
    summary: list[dict[str, Any]] = []
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in trials:
        groups.setdefault((r["config_id"], r["condition"]), []).append(r)
    for cfg in configs:
        for cond in conditions:
            items = groups[(cfg["id"], cond)]
            n = len(items)
            ok = sum(1 for x in items if x["success"])
            lo, hi = wilson_ci_95(ok, n)
            med_ms = float(np.median([x["decode_ms"] for x in items]))
            summary.append(
                {
                    "label": "Digitally tested" if cond == "clean" else "Simulated",
                    "config_id": cfg["id"],
                    "system": cfg["system"],
                    "symbols": cfg["symbols"],
                    "payload_bytes": cfg["payload_bytes"],
                    "parity_pct": cfg["parity_pct"],
                    "img_w": int(cfg["img"].shape[1]),
                    "img_h": int(cfg["img"].shape[0]),
                    "condition": cond,
                    "ok": ok,
                    "n": n,
                    "pass_rate": round(ok / n, 4),
                    "ci_lo": round(lo, 4),
                    "ci_hi": round(hi, 4),
                    "median_decode_ms": round(med_ms, 1),
                }
            )

    summary_json = RESULTS_DIR / "jabcode_vs_xqr_summary.json"
    summary_json.write_text(
        json.dumps(
            {
                "generated_at": dt.datetime.now().astimezone().isoformat(),
                "jabcode_version": "Fraunhofer SIT jabcode 2.0.0 (ISO/IEC 23634)",
                "module_size_px": args.module_size,
                "n_seeds": args.n_seeds,
                "notes": (
                    "All degradation trials are strictly Simulated (no smartphone photos of JAB Code). "
                    "JAB Code 2-symbol docked images are 2:1 aspect (918x1788 px at scale=6) and tested "
                    "under identical apply_simulated_camera/degrade parameters."
                ),
                "capacity_1sym": cap_rows,
                "summary": summary,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Print table
    print("\n=== JAB Code 2.0.0 vs XQR (v0.9.2) — Simulated Head-to-Head ===")
    hdr = f"{'config_id':22s}" + "".join(f" {c[:10]:>10s}" for c in conditions)
    print(hdr)
    for cfg in configs:
        line = f"{cfg['id']:22s}"
        for cond in conditions:
            s = next(x for x in summary if x["config_id"] == cfg["id"] and x["condition"] == cond)
            line += f" {s['ok']:2d}/{s['n']:<2d}({int(round(s['pass_rate']*100)):3d}%)"
        print(line)

    # Chart: heatmap of exact recovery rates + 1-symbol capacity bar comparison
    fig, (ax_cap, ax_hm) = plt.subplots(1, 2, figsize=(13.5, 4.9), gridspec_kw={"width_ratios": [1.0, 2.25]})

    # Left: 1-symbol capacity comparison (random binary bytes)
    cap_labels = ["QR V40-L\n(177², ~7%)", "QR V40-M\n(177², ~15%)", "JAB 1-sym E1\n(145², 37%)", "JAB 1-sym E3\n(145², 45%)", "XQR N=8\n(177², 25%)", "XQR N=8\n(177², 27%)"]
    cap_vals = [2953, 2331, next(r["max_1sym_random_bytes"] for r in cap_rows if r["ecc_level"] == 1), next(r["max_1sym_random_bytes"] for r in cap_rows if r["ecc_level"] == 3), 8465, 8239]
    cap_colors = ["#6c757d", "#adb5bd", "#e07a5f", "#c8553d", "#2a9d8f", "#1d7874"]
    bars = ax_cap.bar(range(len(cap_labels)), cap_vals, color=cap_colors, edgecolor="#222", linewidth=0.6)
    ax_cap.axhline(8192, color="#b00020", linestyle="--", linewidth=1.2, label="8 KiB target (8,192 B)")
    ax_cap.set_xticks(range(len(cap_labels)))
    ax_cap.set_xticklabels(cap_labels, fontsize=6.9, rotation=28, ha="right", rotation_mode="anchor")
    ax_cap.set_ylabel("Max Single-Symbol Payload (bytes)")
    ax_cap.set_title("Single-Symbol Random Payload Capacity\n(Digitally tested / Theoretical)", fontsize=10, fontweight="bold")
    ax_cap.set_ylim(0, 9900)
    ax_cap.legend(fontsize=7.5, loc="upper left")
    ax_cap.grid(axis="y", alpha=0.25)
    for b, v in zip(bars, cap_vals):
        ax_cap.text(b.get_x() + b.get_width() / 2, v + 140, f"{v:,} B", ha="center", va="bottom", fontsize=7.2, fontweight="bold")

    # Right: Simulated pass-rate heatmap
    mat = np.zeros((len(configs), len(conditions)), dtype=np.float64)
    for i, cfg in enumerate(configs):
        for j, cond in enumerate(conditions):
            s = next(x for x in summary if x["config_id"] == cfg["id"] and x["condition"] == cond)
            mat[i, j] = s["pass_rate"] * 100.0
    im = ax_hm.imshow(mat, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
    cond_labels = ["clean\n(n=1)", "cam\nmild", "cam\nmod", "cam\nsevere", "Bayer+\nJPEG75", "CMYK+\ncam_m", "motion\n3px", "motion\n5px"]
    ax_hm.set_xticks(range(len(conditions)))
    ax_hm.set_xticklabels(cond_labels, fontsize=8)
    ax_hm.set_yticks(range(len(configs)))
    ax_hm.set_yticklabels([c["label_short"] for c in configs], fontsize=7.8)
    ax_hm.set_title(f"JAB Code 2.0.0 vs XQR v0.9.2 Recovery Rate\n(Simulated, scale={args.module_size} px/mod, n={args.n_seeds} seeds/cell)", fontsize=10, fontweight="bold")
    for i, cfg in enumerate(configs):
        for j, cond in enumerate(conditions):
            s = next(x for x in summary if x["config_id"] == cfg["id"] and x["condition"] == cond)
            pct = int(round(s["pass_rate"] * 100))
            txt_color = "white" if (pct < 25 or pct > 85) else "black"
            ax_hm.text(j, i, f"{s['ok']}/{s['n']}\n({pct}%)", ha="center", va="center", fontsize=7.0, color=txt_color, fontweight="bold")
    fig.colorbar(im, ax=ax_hm, fraction=0.03, pad=0.02, label="Exact recovery (%)")
    plt.tight_layout()
    chart_path = GRAPHS_DIR / "jabcode_vs_xqr.png"
    fig.savefig(chart_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved:\n  {cap_csv}\n  {trials_csv}\n  {summary_json}\n  {chart_path}")


if __name__ == "__main__":
    main()
