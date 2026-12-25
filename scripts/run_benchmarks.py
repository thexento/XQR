#!/usr/bin/env python3
"""Run reproducible XQR benchmarks and generate CSV/JSON results + PNG charts.

Every output row explicitly carries a ``label`` field:
- ``Theoretical``: exact algebraic/layout calculations
- ``Digitally tested``: lossless encode -> PNG/memory -> decode
- ``Simulated``: software-applied camera degradation (NOT physical/smartphone)

This script never performs or claims physical or smartphone tests.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import segno
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xqr.capacity import block_geometry, capacity_report
from xqr.compression.codecs import available_codecs, measure_codecs
from xqr.constants import COMPRESSION_NAMES
from xqr.decoder import decode_image
from xqr.encoder import encode_payload
from xqr.simulation import (
    apply_color_cast,
    apply_desaturation,
    apply_gaussian_blur,
    apply_gaussian_noise,
    apply_illumination_gradient,
    apply_jpeg,
    apply_perspective,
    apply_resample,
    apply_salt_pepper,
    apply_simulated_camera,
)
from xqr.symbols.palettes import palette_info

PAYLOAD_DIR = ROOT / "benchmarks" / "datasets" / "payloads"
RESULTS_DIR = ROOT / "benchmarks" / "results" / "raw" / "simulation"
GRAPHS_DIR = ROOT / "benchmarks" / "graphs"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Theoretical capacity table
# ---------------------------------------------------------------------------
def bench_capacity() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 16):
        rep = capacity_report(n, "grayscale")
        for ecc in (0, 10, 15, 20, 25, 30):
            g = block_geometry(rep.raw_bytes, ecc)
            rows.append(
                {
                    "label": "Theoretical",
                    "states": n,
                    "data_modules": rep.n_data_modules,
                    "packing_k": rep.packing_k,
                    "packing_b": rep.packing_bits_per_block,
                    "bits_per_symbol": round(rep.bits_per_symbol, 4),
                    "ideal_bits_per_symbol": round(rep.ideal_bits_per_symbol, 4),
                    "raw_bytes": rep.raw_bytes,
                    "ecc_pct": ecc,
                    "data_bytes": g.data_bytes,
                    "parity_bytes": g.parity_bytes,
                    "rs_blocks": g.n_blocks,
                    "max_block_size": g.max_block_size,
                    "fits_8kib_raw": g.data_bytes >= 8192,
                }
            )
    write_csv(RESULTS_DIR / "capacity.csv", rows)
    write_json(RESULTS_DIR / "capacity.json", rows)
    return rows


# ---------------------------------------------------------------------------
# 2. Compression benchmark (Experiment A)
# ---------------------------------------------------------------------------
def bench_compression() -> list[dict[str, Any]]:
    codecs = available_codecs()
    caps = {
        n: block_geometry(capacity_report(n, "grayscale").raw_bytes, 15).data_bytes
        for n in (2, 4, 6, 8)
    }
    rows: list[dict[str, Any]] = []
    for p in sorted(PAYLOAD_DIR.iterdir()):
        if not p.is_file():
            continue
        data = p.read_bytes()
        for m in measure_codecs(data, codecs):
            cname = COMPRESSION_NAMES[m.codec_id]
            row = {
                "label": "Digitally tested",
                "dataset": p.name,
                "original_bytes": len(data),
                "codec": cname,
                "compressed_bytes": m.compressed_size,
                "ratio": round(m.ratio, 4),
                "savings_pct": round((1.0 - m.ratio) * 100.0, 2),
                "compress_ms": round(m.time_ms, 3),
                "roundtrip_ok": m.ok,
                "fits_n2_ecc15": m.compressed_size <= caps[2],
                "fits_n4_ecc15": m.compressed_size <= caps[4],
                "fits_n6_ecc15": m.compressed_size <= caps[6],
                "fits_n8_ecc15": m.compressed_size <= caps[8],
            }
            rows.append(row)
    write_csv(RESULTS_DIR / "compression.csv", rows)
    write_json(RESULTS_DIR / "compression.json", rows)
    return rows


# ---------------------------------------------------------------------------
# 3. Grayscale sweep (Experiment B)
# ---------------------------------------------------------------------------
def _eval_trial(
    sym,
    img: np.ndarray,
    *,
    label: str,
    condition: str,
    param_name: str,
    param_value: float,
    color_space: str = "lab",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    res = decode_image(img, truth=sym, color_space=color_space)
    payload_match = res.success and (res.payload == sym.payload)
    rs = res.stats.get("rs", {})
    row: dict[str, Any] = {
        "label": label,
        "kind": sym.kind,
        "states": sym.states,
        "color_family": sym.color_family,
        "color_space": color_space,
        "ecc_pct": sym.ecc_pct,
        "scale": sym.scale,
        "payload_bytes": len(sym.payload),
        "condition": condition,
        "param_name": param_name,
        "param_value": param_value,
        "success": payload_match,
        "ser": round(float(res.stats.get("symbol_error_rate", -1.0)), 6),
        "symbol_errors": int(res.stats.get("symbol_errors", -1)),
        "rs_failed_blocks": int(rs.get("failed_blocks", -1)),
        "rs_corrected_bytes": int(rs.get("total_corrected_bytes", -1)),
        "rs_erasures": int(rs.get("total_erasures", -1)),
        "detect_method": res.detection_method or "",
        "decode_ms": round(res.decode_time_ms, 2),
        "error": res.error or "",
    }
    if extra:
        row.update(extra)
    return row


def bench_grayscale() -> list[dict[str, Any]]:
    rng = np.random.default_rng(11)
    rows: list[dict[str, Any]] = []
    for states in (2, 3, 4, 5, 6, 8, 16):
        cap = block_geometry(capacity_report(states, "grayscale").raw_bytes, 15).data_bytes
        plen = min(2048, cap)
        payload = rng.integers(0, 256, size=plen, dtype=np.uint8).tobytes()
        sym = encode_payload(payload, states=states, kind="grayscale", ecc_pct=15, compression="none", scale=6)
        rows.append(_eval_trial(sym, sym.image, label="Digitally tested", condition="clean", param_name="none", param_value=0))
        for sigma in (0.4, 0.7, 1.0, 1.4):
            rows.append(_eval_trial(sym, apply_gaussian_blur(sym.image, sigma), label="Simulated", condition="gaussian_blur", param_name="sigma", param_value=sigma))
        for sigma in (4.0, 8.0, 14.0, 22.0):
            rows.append(_eval_trial(sym, apply_gaussian_noise(sym.image, sigma, seed=100 + states), label="Simulated", condition="gaussian_noise", param_name="sigma", param_value=sigma))
        for q in (90, 75, 55, 35):
            rows.append(_eval_trial(sym, apply_jpeg(sym.image, q, subsampling=2), label="Simulated", condition="jpeg_420", param_name="quality", param_value=q))
        for g in (0.20, 0.40, 0.60):
            rows.append(_eval_trial(sym, apply_illumination_gradient(sym.image, g), label="Simulated", condition="illum_gradient", param_name="strength", param_value=g))
        for sev in ("mild", "moderate", "severe"):
            rows.append(_eval_trial(sym, apply_simulated_camera(sym.image, sev, seed=200 + states), label="Simulated", condition=f"camera_{sev}", param_name="severity", param_value={"mild": 1, "moderate": 2, "severe": 3}[sev]))
    write_csv(RESULTS_DIR / "grayscale.csv", rows)
    return rows


# ---------------------------------------------------------------------------
# 4. Colour sweep (Experiment C)
# ---------------------------------------------------------------------------
def bench_color() -> list[dict[str, Any]]:
    rng = np.random.default_rng(22)
    rows: list[dict[str, Any]] = []
    palette_meta: list[dict[str, Any]] = []
    for family in ("print", "maxsep"):
        for n in (2, 3, 4, 5, 6, 7, 8):
            pi = palette_info("color", n, color_family=family)
            palette_meta.append(
                {
                    "label": "Theoretical",
                    "family": family,
                    "states": n,
                    "min_delta_e_lab": round(pi.min_delta_e, 2),
                    "colors_rgb": pi.colors,
                }
            )
    write_json(RESULTS_DIR / "color_palettes.json", palette_meta)

    for family in ("print", "maxsep"):
        for states in (4, 6, 8):
            payload = rng.integers(0, 256, size=2048, dtype=np.uint8).tobytes()
            sym = encode_payload(
                payload,
                states=states,
                kind="color",
                ecc_pct=15,
                compression="none",
                color_family=family,
                scale=6,
            )
            min_de = round(palette_info("color", states, color_family=family).min_delta_e, 2)
            extra = {"min_delta_e": min_de}
            for cs in ("lab", "rgb"):
                rows.append(_eval_trial(sym, sym.image, label="Digitally tested", condition="clean", param_name="none", param_value=0, color_space=cs, extra=extra))
                for q in (90, 75, 55, 35):
                    rows.append(_eval_trial(sym, apply_jpeg(sym.image, q, subsampling=2), label="Simulated", condition="jpeg_420", param_name="quality", param_value=q, color_space=cs, extra=extra))
                for cast in (0.3, 0.6, 0.9):
                    rows.append(_eval_trial(sym, apply_color_cast(sym.image, cast), label="Simulated", condition="color_cast", param_name="strength", param_value=cast, color_space=cs, extra=extra))
                for loss in (0.25, 0.50, 0.75):
                    rows.append(_eval_trial(sym, apply_desaturation(sym.image, loss), label="Simulated", condition="desaturation", param_name="loss", param_value=loss, color_space=cs, extra=extra))
                if cs == "lab":
                    for sigma in (0.4, 0.8, 1.2):
                        rows.append(_eval_trial(sym, apply_gaussian_blur(sym.image, sigma), label="Simulated", condition="gaussian_blur", param_name="sigma", param_value=sigma, color_space=cs, extra=extra))
                    for sev in ("mild", "moderate", "severe"):
                        rows.append(_eval_trial(sym, apply_simulated_camera(sym.image, sev, seed=300 + states), label="Simulated", condition=f"camera_{sev}", param_name="severity", param_value={"mild": 1, "moderate": 2, "severe": 3}[sev], color_space=cs, extra=extra))
    write_csv(RESULTS_DIR / "color.csv", rows)
    return rows


# ---------------------------------------------------------------------------
# 5. Shape scale & degradation sweep (Experiment D)
# ---------------------------------------------------------------------------
def bench_shape() -> list[dict[str, Any]]:
    rng = np.random.default_rng(33)
    payload = rng.integers(0, 256, size=1500, dtype=np.uint8).tobytes()
    rows: list[dict[str, Any]] = []
    # Scale sweep on clean images
    for states in (2, 3, 4):
        for scale in (4, 6, 8, 10, 12, 16):
            sym = encode_payload(payload, states=states, kind="shape", ecc_pct=15, compression="none", scale=scale)
            rows.append(_eval_trial(sym, sym.image, label="Digitally tested", condition="clean_scale", param_name="scale", param_value=scale))
    # Degradation sweeps at working scale 12
    for states in (3, 4):
        sym = encode_payload(payload, states=states, kind="shape", ecc_pct=15, compression="none", scale=12)
        for sigma in (0.5, 1.0, 1.5):
            rows.append(_eval_trial(sym, apply_gaussian_blur(sym.image, sigma), label="Simulated", condition="gaussian_blur", param_name="sigma", param_value=sigma))
        for sigma in (4.0, 8.0, 14.0):
            rows.append(_eval_trial(sym, apply_gaussian_noise(sym.image, sigma, seed=400 + states), label="Simulated", condition="gaussian_noise", param_name="sigma", param_value=sigma))
        for q in (85, 65, 45):
            rows.append(_eval_trial(sym, apply_jpeg(sym.image, q, subsampling=2), label="Simulated", condition="jpeg_420", param_name="quality", param_value=q))
        for sev in ("mild", "moderate"):
            rows.append(_eval_trial(sym, apply_simulated_camera(sym.image, sev, seed=500 + states), label="Simulated", condition=f"camera_{sev}", param_name="severity", param_value={"mild": 1, "moderate": 2}[sev]))
    write_csv(RESULTS_DIR / "shape.csv", rows)
    return rows


# ---------------------------------------------------------------------------
# 6. Hybrid shape x tone sweep (Experiment E)
# ---------------------------------------------------------------------------
def bench_hybrid() -> list[dict[str, Any]]:
    rng = np.random.default_rng(44)
    payload = rng.integers(0, 256, size=2048, dtype=np.uint8).tobytes()
    rows: list[dict[str, Any]] = []
    for states in (4, 6, 8):
        for scale in (8, 12):
            sym = encode_payload(payload, states=states, kind="hybrid", ecc_pct=15, compression="none", scale=scale)
            rows.append(_eval_trial(sym, sym.image, label="Digitally tested", condition="clean_scale", param_name="scale", param_value=scale))
        sym12 = encode_payload(payload, states=states, kind="hybrid", ecc_pct=15, compression="none", scale=12)
        for sigma in (0.5, 1.0):
            rows.append(_eval_trial(sym12, apply_gaussian_blur(sym12.image, sigma), label="Simulated", condition="gaussian_blur", param_name="sigma", param_value=sigma))
        for sigma in (4.0, 8.0):
            rows.append(_eval_trial(sym12, apply_gaussian_noise(sym12.image, sigma, seed=600 + states), label="Simulated", condition="gaussian_noise", param_name="sigma", param_value=sigma))
        for q in (85, 65):
            rows.append(_eval_trial(sym12, apply_jpeg(sym12.image, q, subsampling=2), label="Simulated", condition="jpeg_420", param_name="quality", param_value=q))
        for sev in ("mild", "moderate"):
            rows.append(_eval_trial(sym12, apply_simulated_camera(sym12.image, sev, seed=700 + states), label="Simulated", condition=f"camera_{sev}", param_name="severity", param_value={"mild": 1, "moderate": 2}[sev]))
    write_csv(RESULTS_DIR / "hybrid.csv", rows)
    return rows


# ---------------------------------------------------------------------------
# 7. 8 KiB (8192 B) stress test
# ---------------------------------------------------------------------------
def bench_stress_8kb() -> list[dict[str, Any]]:
    raw_8k = (PAYLOAD_DIR / "sample_random_8k.bin").read_bytes()
    json_8k = (PAYLOAD_DIR / "sample_json.json").read_bytes()
    assert len(raw_8k) == 8192 and len(json_8k) == 8192
    configs = [
        ("incompressible_raw", raw_8k, "grayscale", 6, 15, "none", 6),
        ("incompressible_raw", raw_8k, "grayscale", 8, 15, "none", 6),
        ("incompressible_raw", raw_8k, "color", 6, 15, "none", 6),
        ("incompressible_raw", raw_8k, "color", 8, 15, "none", 6),
        ("incompressible_raw", raw_8k, "color", 8, 25, "none", 6),
        ("incompressible_raw", raw_8k, "hybrid", 6, 15, "none", 12),
        ("incompressible_raw", raw_8k, "hybrid", 8, 15, "none", 12),
        ("compressible_json", json_8k, "grayscale", 4, 15, "auto", 6),
        ("compressible_json", json_8k, "binary", 2, 15, "auto", 6),
    ]
    rows: list[dict[str, Any]] = []
    for mode_label, payload, kind, states, ecc, comp, scale in configs:
        sym = encode_payload(
            payload,
            states=states,
            kind=kind,
            ecc_pct=ecc,
            compression=comp,
            scale=scale,
        )
        extra = {
            "payload_mode": mode_label,
            "compressed_bytes": len(sym.compressed),
            "compression": sym.header.compression,
            "data_capacity_bytes": sym.capacity_bytes,
            "occupancy_pct": round(100.0 * len(sym.compressed) / sym.capacity_bytes, 2),
        }
        rows.append(_eval_trial(sym, sym.image, label="Digitally tested", condition="clean", param_name="none", param_value=0, extra=extra))
        for sev in ("mild", "moderate", "severe"):
            rows.append(_eval_trial(sym, apply_simulated_camera(sym.image, sev, seed=800 + states), label="Simulated", condition=f"camera_{sev}", param_name="severity", param_value={"mild": 1, "moderate": 2, "severe": 3}[sev], extra=extra))
        rows.append(_eval_trial(sym, apply_jpeg(sym.image, 75, subsampling=2), label="Simulated", condition="jpeg_420", param_name="quality", param_value=75, extra=extra))
        rows.append(_eval_trial(sym, apply_gaussian_noise(sym.image, 8.0, seed=900 + states), label="Simulated", condition="gaussian_noise", param_name="sigma", param_value=8.0, extra=extra))
    write_csv(RESULTS_DIR / "stress_8kb.csv", rows)
    return rows


# ---------------------------------------------------------------------------
# 8. Traditional QR V40 baseline (segno + zbarimg)
# ---------------------------------------------------------------------------
def _zbar_decode(img_rgb: np.ndarray) -> tuple[bool, bytes | None, float]:
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp = Path(f.name)
    try:
        Image.fromarray(img_rgb, mode="RGB").save(tmp, format="PNG")
        t0 = time.perf_counter()
        proc = subprocess.run(
            ["zbarimg", "--raw", "-q", str(tmp)],
            capture_output=True,
            timeout=15,
        )
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode == 0 and proc.stdout:
            data = proc.stdout[:-1] if proc.stdout.endswith(b"\n") else proc.stdout
            return True, data, dt_ms
        return False, None, dt_ms
    finally:
        tmp.unlink(missing_ok=True)


def bench_qr_baseline() -> list[dict[str, Any]]:
    levels = [("L", 2953), ("M", 2331), ("Q", 1663), ("H", 1273)]
    rows: list[dict[str, Any]] = []
    for ec, cap in levels:
        # Use printable ASCII so zbarimg --raw preserves bytes unambiguously.
        payload = (f"QR-V40-{ec}-" * (cap // 10 + 1)).encode("ascii")[:cap]
        qr = segno.make(payload, version=40, error=ec.lower(), mode="byte", boost_error=False)
        buf = io.BytesIO()
        qr.save(buf, kind="png", scale=6, border=4)
        buf.seek(0)
        img = np.array(Image.open(buf).convert("RGB"), dtype=np.uint8)
        for cond, label, degraded in [
            ("clean", "Digitally tested", img),
            ("jpeg_q75", "Simulated", apply_jpeg(img, 75, subsampling=2)),
            ("blur_0.7", "Simulated", apply_gaussian_blur(img, 0.7)),
            ("noise_8", "Simulated", apply_gaussian_noise(img, 8.0, seed=55)),
            ("camera_mild", "Simulated", apply_simulated_camera(img, "mild", seed=66)),
            ("camera_moderate", "Simulated", apply_simulated_camera(img, "moderate", seed=77)),
            ("camera_severe", "Simulated", apply_simulated_camera(img, "severe", seed=88)),
        ]:
            ok, got, dt_ms = _zbar_decode(degraded)
            rows.append(
                {
                    "label": label,
                    "format": f"QR_V40_{ec}",
                    "capacity_bytes": cap,
                    "condition": cond,
                    "success": bool(ok and got == payload),
                    "decode_ms": round(dt_ms, 2),
                }
            )
    write_csv(RESULTS_DIR / "qr_baseline.csv", rows)
    return rows


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def make_charts(
    cap_rows: list[dict[str, Any]],
    comp_rows: list[dict[str, Any]],
    gray_rows: list[dict[str, Any]],
    color_rows: list[dict[str, Any]],
    shape_rows: list[dict[str, Any]],
    hybrid_rows: list[dict[str, Any]],
    stress_rows: list[dict[str, Any]],
    qr_rows: list[dict[str, Any]],
) -> None:
    plt.rcParams.update({"figure.dpi": 140, "font.size": 9})

    # 1. Capacity vs states
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for ecc, color in [(0, "#1f2937"), (15, "#2563eb"), (25, "#059669"), (30, "#d97706")]:
        sub = [r for r in cap_rows if r["ecc_pct"] == ecc]
        ax.plot([r["states"] for r in sub], [r["data_bytes"] for r in sub], marker="o", label=f"ECC {ecc}%", color=color, linewidth=2)
    ax.axhline(8192, color="#dc2626", linestyle="--", linewidth=1.6, label="8 KiB target (8192 B)")
    ax.axhline(2953, color="#6b7280", linestyle=":", linewidth=1.4, label="QR V40-L (2953 B)")
    ax.set_xlabel("States per module (N)")
    ax.set_ylabel("Usable data capacity (bytes)")
    ax.set_title("XQR 177x177 Theoretical Capacity vs. State Count [Theoretical]")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "capacity_vs_states.png")
    plt.close(fig)

    # 2. XQR vs QR V40 capacity bar chart
    labels = ["QR V40-H", "QR V40-Q", "QR V40-M", "QR V40-L", "XQR N=2", "XQR N=4", "XQR N=6", "XQR N=8", "XQR N=16"]
    vals = [
        1273, 1663, 2331, 2953,
        next(r["data_bytes"] for r in cap_rows if r["states"] == 2 and r["ecc_pct"] == 15),
        next(r["data_bytes"] for r in cap_rows if r["states"] == 4 and r["ecc_pct"] == 15),
        next(r["data_bytes"] for r in cap_rows if r["states"] == 6 and r["ecc_pct"] == 15),
        next(r["data_bytes"] for r in cap_rows if r["states"] == 8 and r["ecc_pct"] == 15),
        next(r["data_bytes"] for r in cap_rows if r["states"] == 16 and r["ecc_pct"] == 15),
    ]
    colors = ["#9ca3af"] * 4 + ["#2563eb" if v < 8192 else "#059669" for v in vals[4:]]
    fig, ax = plt.subplots(figsize=(8.6, 4.5))
    bars = ax.bar(labels, vals, color=colors)
    ax.axhline(8192, color="#dc2626", linestyle="--", linewidth=1.5, label="8 KiB target (8192 B)")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 180, f"{v}", ha="center", va="bottom", fontsize=8)
    ax.set_ylabel("Payload capacity (bytes, XQR @ 15% ECC)")
    ax.set_title("Traditional QR V40 vs. XQR 177x177 Capacity [Theoretical]")
    ax.tick_params(axis="x", rotation=20)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "xqr_vs_qr_capacity.png")
    plt.close(fig)

    # 3. Compression ratios
    datasets = sorted({r["dataset"] for r in comp_rows})
    codecs = ["deflate", "zstd", "brotli", "lzma2"]
    x = np.arange(len(datasets))
    w = 0.19
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for i, c in enumerate(codecs):
        ratios = [next(r["ratio"] for r in comp_rows if r["dataset"] == d and r["codec"] == c) for d in datasets]
        ax.bar(x + (i - 1.5) * w, ratios, width=w, label=c)
    ax.axhline(1.0, color="#111827", linestyle="--", linewidth=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels([d.replace("sample_", "") for d in datasets], rotation=25, ha="right")
    ax.set_ylabel("Compressed / Original size ratio (lower = better)")
    ax.set_title("Compression Ratios Across Representative Datasets [Digitally tested]")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "compression_ratios.png")
    plt.close(fig)

    # 4. Grayscale degradation SER curves
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.0), sharey=True)
    for ax, cond, title in [
        (axes[0], "gaussian_blur", "Gaussian Blur (sigma px)"),
        (axes[1], "gaussian_noise", "Gaussian Noise (sigma)"),
        (axes[2], "jpeg_420", "JPEG 4:2:0 Quality"),
    ]:
        for states in (2, 4, 6, 8, 16):
            sub = [r for r in gray_rows if r["states"] == states and r["condition"] == cond]
            if not sub:
                continue
            sub.sort(key=lambda r: r["param_value"])
            ax.plot([r["param_value"] for r in sub], [max(r["ser"], 1e-5) for r in sub], marker="o", label=f"N={states}")
        ax.set_yscale("log")
        ax.set_xlabel(title)
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("Symbol Error Rate (log scale)")
    axes[2].legend(loc="best")
    fig.suptitle("Grayscale XQR Symbol Error Rate Under Degradation [Simulated]")
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "grayscale_degradation.png")
    plt.close(fig)

    # 5. Colour palettes degradation (print vs maxsep, LAB)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
    for ax, cond, title in [
        (axes[0], "jpeg_420", "JPEG 4:2:0 Quality"),
        (axes[1], "color_cast", "White-Balance Color Cast Strength"),
    ]:
        for family, ls in [("print", "-"), ("maxsep", "--")]:
            for states in (4, 6, 8):
                sub = [r for r in color_rows if r["color_family"] == family and r["color_space"] == "lab" and r["states"] == states and r["condition"] == cond]
                sub.sort(key=lambda r: r["param_value"])
                ax.plot([r["param_value"] for r in sub], [max(r["ser"], 1e-5) for r in sub], marker="o", linestyle=ls, label=f"{family} N={states}")
        ax.set_yscale("log")
        ax.set_xlabel(title)
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("Symbol Error Rate (log scale)")
    axes[1].legend(fontsize=7, ncol=2)
    fig.suptitle("Colour XQR (CIELAB Classifier): print vs maxsep [Simulated]")
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "color_palettes_degradation.png")
    plt.close(fig)

    # 6. Shape scale sweep + Hybrid clean vs degraded
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    for states in (2, 3, 4):
        sub = [r for r in shape_rows if r["states"] == states and r["condition"] == "clean_scale"]
        sub.sort(key=lambda r: r["param_value"])
        axes[0].plot([r["param_value"] for r in sub], [max(r["ser"], 1e-5) for r in sub], marker="o", label=f"shape N={states}")
    axes[0].set_yscale("log")
    axes[0].set_xlabel("Module render scale (px/module)")
    axes[0].set_ylabel("Symbol Error Rate (log scale)")
    axes[0].set_title("Shape Scale Sweep [Digitally tested]")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend()

    conds = ["clean_scale", "camera_mild", "camera_moderate"]
    x = np.arange(len(conds))
    w = 0.25
    for i, states in enumerate((4, 6, 8)):
        sers = []
        for c in conds:
            matches = [r for r in hybrid_rows if r["states"] == states and r["condition"] == c and (c != "clean_scale" or r["param_value"] == 12)]
            sers.append(matches[0]["ser"] if matches else 0.0)
        axes[1].bar(x + (i - 1) * w, sers, width=w, label=f"hybrid N={states}")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(["clean (s=12)", "cam mild", "cam mod"])
    axes[1].set_ylabel("Symbol Error Rate")
    axes[1].set_title("Hybrid (Shape x Tone, scale 12) [Simulated]")
    axes[1].grid(True, axis="y", alpha=0.3)
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "shape_hybrid_scale_degradation.png")
    plt.close(fig)

    # 7. 8 KiB stress test + QR V40 baseline heatmap
    cond_order = ["clean", "jpeg_420", "gaussian_noise", "camera_mild", "camera_moderate", "camera_severe"]
    cfgs = []
    seen = set()
    for r in stress_rows:
        key = (r["payload_mode"], r["kind"], r["states"], r["ecc_pct"], r["compression"])
        if key not in seen:
            seen.add(key)
            cfgs.append(key)
    mat = np.zeros((len(cfgs), len(cond_order)), dtype=float)
    for i, key in enumerate(cfgs):
        for j, cond in enumerate(cond_order):
            match = [r for r in stress_rows if (r["payload_mode"], r["kind"], r["states"], r["ecc_pct"], r["compression"]) == key and r["condition"] == cond]
            if match:
                mat[i, j] = 1.0 if match[0]["success"] else 0.0
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    im = ax.imshow(mat, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(cond_order)))
    ax.set_xticklabels(cond_order, rotation=20, ha="right")
    ax.set_yticks(range(len(cfgs)))
    ax.set_yticklabels([f"{k[1]} N={k[2]} @{k[3]}% ({k[4]}, {k[0][:4]})" for k in cfgs])
    for i in range(len(cfgs)):
        for j in range(len(cond_order)):
            ax.text(j, i, "PASS" if mat[i, j] > 0.5 else "FAIL", ha="center", va="center", fontsize=8, fontweight="bold", color="#111827")
    ax.set_title("8 KiB (8192 B) Stress Test Recovery Matrix [Digitally tested / Simulated]")
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "stress_8kb_comparison.png")
    plt.close(fig)


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()

    print("[1/8] Capacity table...")
    cap_rows = bench_capacity()
    print("[2/8] Compression codecs...")
    comp_rows = bench_compression()
    print("[3/8] Grayscale degradation sweep...")
    gray_rows = bench_grayscale()
    print("[4/8] Colour palette & LAB/RGB sweep...")
    color_rows = bench_color()
    print("[5/8] Shape scale & degradation sweep...")
    shape_rows = bench_shape()
    print("[6/8] Hybrid shape x tone sweep...")
    hybrid_rows = bench_hybrid()
    print("[7/8] 8 KiB stress test...")
    stress_rows = bench_stress_8kb()
    print("[8/8] QR V40 baseline (segno + zbarimg)...")
    qr_rows = bench_qr_baseline()

    print("Generating charts...")
    make_charts(cap_rows, comp_rows, gray_rows, color_rows, shape_rows, hybrid_rows, stress_rows, qr_rows)

    summary = {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "runtime_seconds": round(time.perf_counter() - t_start, 2),
        "labels_used": ["Theoretical", "Digitally tested", "Simulated"],
        "physical_or_smartphone_tests": False,
        "counts": {
            "capacity": len(cap_rows),
            "compression": len(comp_rows),
            "grayscale": len(gray_rows),
            "color": len(color_rows),
            "shape": len(shape_rows),
            "hybrid": len(hybrid_rows),
            "stress_8kb": len(stress_rows),
            "qr_baseline": len(qr_rows),
        },
        "stress_8kb_pass_rate_simulated": round(
            sum(1 for r in stress_rows if r["label"] == "Simulated" and r["success"])
            / max(1, sum(1 for r in stress_rows if r["label"] == "Simulated")),
            4,
        ),
        "qr_baseline_pass_rate_simulated": round(
            sum(1 for r in qr_rows if r["label"] == "Simulated" and r["success"])
            / max(1, sum(1 for r in qr_rows if r["label"] == "Simulated")),
            4,
        ),
    }
    write_json(RESULTS_DIR / "summary.json", summary)
    print(f"Done in {summary['runtime_seconds']} s.")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
