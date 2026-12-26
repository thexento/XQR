#!/usr/bin/env python3
"""Exact 5-device blind decoder ablation across unmodified Git snapshots:
  - v0.9.0 (commit b0a65d1): fixed central box average + calibration-strip medians
  - v0.9.1 (commit 23caa7a): 9-pt quadratic polywarp + 3x3 center + core-margin colour EM
  - v0.9.2 (commit bd1ee19): blind Sobel edge-energy local lattice snapping + prior anchor

Runs ALL real XQR smartphone captures across all 5 Android devices (3 brands,
Android 11/15/16/17). All results are strictly ``Smartphone tested`` (``screen``).
Ground-truth ``symbol`` is passed solely for post-decode SER diagnostics.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import subprocess
import sys
import tarfile
import tempfile
import time
from io import BytesIO
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
REPO_CAPS = ROOT / "benchmarks" / "datasets" / "generated" / "smartphone_captures"
DL_CAPS = Path("/home/xento7z/Downloads/benchmarks/datasets/generated/smartphone_captures")
OUT_DIR = ROOT / "benchmarks" / "results" / "raw" / "smartphone"
GRAPHS_DIR = ROOT / "benchmarks" / "graphs"

VERSIONS = [
    ("v0.9.0", "b0a65d1"),
    ("v0.9.1", "23caa7a"),
    ("v0.9.2", "bd1ee19"),
]


def wilson_ci_95(ok: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = ok / n
    d = 1.0 + (z * z) / n
    c = (p + (z * z) / (2.0 * n)) / d
    h = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def extract_git_src(commit: str, dest: Path) -> None:
    raw = subprocess.check_output(["git", "archive", commit, "src"], cwd=str(ROOT))
    with tarfile.open(fileobj=BytesIO(raw), mode="r:*") as tf:
        tf.extractall(dest, filter="data")


def collect_manifest() -> list[dict[str, Any]]:
    """Build exact photo -> ground-truth config manifest for all 7 capture folders (199 XQR photos)."""
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "scripts"))
    from decode_capture_runs import parse_metadata
    from run_smartphone_bench import build_suite
    from xqr.capacity import block_geometry, capacity_report

    def _cap(st: int, ecc: int) -> int:
        return block_geometry(capacity_report(st, "grayscale").raw_bytes, ecc).data_bytes

    items: list[dict[str, Any]] = []

    # 1. Xiaomi 2404ARN45A quick (20 photos, v0.9.0 suite with gray_n6)
    quick_csv = OUT_DIR / "smartphone_trials.csv"
    quick_rows = list(csv.DictReader(quick_csv.open(encoding="utf-8")))
    specs = [
        ("qr_v40_l", None),
        ("binary_n2_e15", ("binary", 2, 15, "print", _cap(2, 15), 4)),
        ("gray_n4_e15", ("grayscale", 4, 15, "print", _cap(4, 15), 4)),
        ("gray_n6_e15_8k", ("grayscale", 6, 15, "print", 8192, 4)),
        ("color_n6_print_e15_8k", ("color", 6, 15, "print", 8192, 4)),
        ("color_n8_print_e25_8k", ("color", 8, 25, "print", 8192, 4)),
        ("color_n8_maxsep_e25_8k", ("color", 8, 25, "maxsep", 8192, 4)),
    ]
    idx = 0
    spec_list = []
    for rep in range(1, 4):
        for cid, cfg in specs:
            spec_list.append((cid, cfg, idx))
            idx += 1
    for row, (cid, cfg, sidx) in zip(quick_rows, spec_list):
        if cfg is None or not row["photo_file"]:
            continue
        kind, st, ecc, fam, plen, sc = cfg
        rng = np.random.default_rng(9000 + sidx * 17)
        pl = rng.integers(0, 256, size=plen, dtype=np.uint8).tobytes()
        items.append(
            {
                "run_id": "xiaomi_2404arn45a_quick",
                "device_model": "Xiaomi 2404ARN45A",
                "brand": "Xiaomi",
                "android_version": "15",
                "case_id": cid,
                "kind": kind,
                "states": st,
                "ecc_pct": ecc,
                "color_family": fam,
                "scale": sc,
                "payload_hex": pl.hex(),
                "photo_path": str(REPO_CAPS / "20261220_112750" / row["photo_file"]),
                "photo_file": row["photo_file"],
            }
        )

    # 2 & 3. Xiaomi 8k suites (30 photos each)
    for run_id, folder, csv_name, dev in [
        ("xiaomi_2404arn45a_8k", "xiaomi_2404arn45a_8k_20261220_114405", "smartphone_xiaomi_2404arn45a_8k_20261220_114405_trials.csv", "Xiaomi 2404ARN45A"),
        ("xiaomi_23053rn02a_8k", "xiaomi_23053rn02a_8k_20261220_115639", "smartphone_xiaomi_23053rn02a_8k_20261220_115639_trials.csv", "Xiaomi 23053RN02A"),
    ]:
        rows = list(csv.DictReader((OUT_DIR / csv_name).open(encoding="utf-8")))
        cases = build_suite("8k", 5)
        for row, case in zip(rows, cases):
            if case.symbol is None or not row["photo_file"]:
                continue
            items.append(
                {
                    "run_id": run_id,
                    "device_model": dev,
                    "brand": "Xiaomi",
                    "android_version": "15",
                    "case_id": case.case_id,
                    "kind": case.symbol.kind,
                    "states": case.symbol.states,
                    "ecc_pct": case.symbol.ecc_pct,
                    "color_family": case.color_family,
                    "scale": int(getattr(case.symbol, "scale", 4)),
                    "payload_hex": case.symbol.payload.hex(),
                    "photo_path": str(REPO_CAPS / folder / row["photo_file"]),
                    "photo_file": row["photo_file"],
                }
            )

    # 4-7. Friend capture folders with metadata.txt
    for folder in sorted(DL_CAPS.iterdir()):
        meta_path = folder / "metadata.txt"
        if not meta_path.exists():
            continue
        _, dev, _, trials = parse_metadata(meta_path)
        model = dev.get("model", folder.name)
        mfr = dev.get("manufacturer", "").strip()
        disp_brand = "realme" if "realme" in mfr.lower() else ("Samsung" if "samsung" in mfr.lower() else mfr)
        disp_dev = f"{disp_brand} {model}" if model and disp_brand.lower() not in model.lower() else (model or folder.name)
        android_v = dev.get("android_version", "")
        for t in trials:
            if "qr" in t.get("kind", "").lower() or t.get("case_id", "").lower().startswith("qr_"):
                continue
            pf = t.get("photo_file", "")
            pp = folder / pf
            if not pf or not pp.exists():
                continue
            items.append(
                {
                    "run_id": folder.name,
                    "device_model": disp_dev,
                    "brand": disp_brand,
                    "android_version": android_v,
                    "case_id": t["case_id"],
                    "kind": t["kind"],
                    "states": int(t["states"]),
                    "ecc_pct": int(t["ecc_pct"]),
                    "color_family": t.get("color_family", "print") or "print",
                    "scale": int(t.get("scale", "4") or 4),
                    "payload_hex": t["payload_hex"],
                    "photo_path": str(pp),
                    "photo_file": pf,
                }
            )

    return items


WORKER_CODE = r"""
import json, sys
from pathlib import Path
src_dir, manifest_path, out_path, version_tag = sys.argv[1:5]
sys.path.insert(0, src_dir)
from concurrent.futures import ThreadPoolExecutor
from xqr.encoder import encode_payload
from xqr.decoder import decode_image

items = json.loads(Path(manifest_path).read_text())

def run_one(it):
    pl = bytes.fromhex(it["payload_hex"])
    sym = encode_payload(
        pl,
        states=it["states"],
        kind=it["kind"],
        ecc_pct=it["ecc_pct"],
        compression="none",
        color_family=it["color_family"],
        scale=it["scale"],
    )
    res_lab = decode_image(it["photo_path"], truth=sym, color_space="lab")
    ok_lab = bool(res_lab.success and res_lab.payload == pl)
    ser_lab = float(res_lab.stats.get("symbol_error_rate", -1.0))
    ok_rgb = ""
    ser_rgb = ""
    if sym.kind == "color":
        res_rgb = decode_image(it["photo_path"], truth=sym, color_space="rgb")
        ok_rgb = bool(res_rgb.success and res_rgb.payload == pl)
        ser_rgb = round(float(res_rgb.stats.get("symbol_error_rate", -1.0)), 6)
    return {
        "label": "Smartphone tested",
        "capture_medium": "screen",
        "version": version_tag,
        "run_id": it["run_id"],
        "device_model": it["device_model"],
        "brand": it["brand"],
        "android_version": it["android_version"],
        "case_id": it["case_id"],
        "kind": it["kind"],
        "states": it["states"],
        "ecc_pct": it["ecc_pct"],
        "color_family": it["color_family"],
        "payload_bytes": len(pl),
        "photo_file": it["photo_file"],
        "detected": res_lab.error is None or "finder" not in (res_lab.error or "").lower(),
        "success_lab": ok_lab,
        "ser_lab": round(ser_lab, 6) if ser_lab >= 0 else "",
        "success_rgb": ok_rgb,
        "ser_rgb": ser_rgb,
        "decode_ms": round(float(res_lab.decode_time_ms), 1),
        "error": res_lab.error or "",
    }

with ThreadPoolExecutor(max_workers=6) as ex:
    rows = list(ex.map(run_one, items))
Path(out_path).write_text(json.dumps(rows))
print(f"{version_tag}: decoded {len(rows)} photos, LAB ok={sum(1 for r in rows if r['success_lab'])}")
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = collect_manifest()
    print(f"Collected {len(manifest)} XQR real smartphone photos across 5 devices.")
    assert len(manifest) == 199, f"Expected 199 XQR photos, got {len(manifest)}"
    by_dev: dict[str, int] = {}
    for m in manifest:
        by_dev[m["device_model"]] = by_dev.get(m["device_model"], 0) + 1
    for d, n in sorted(by_dev.items()):
        print(f"   {d}: {n} XQR photos")

    missing = [m["photo_path"] for m in manifest if not Path(m["photo_path"]).exists()]
    if missing:
        raise FileNotFoundError(f"Missing {len(missing)} photo files, e.g. {missing[0]}")

    all_rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        man_path = td_path / "manifest.json"
        man_path.write_text(json.dumps(manifest))

        for ver, commit in VERSIONS:
            vdir = td_path / ver
            vdir.mkdir()
            extract_git_src(commit, vdir)
            out_json = td_path / f"{ver}.json"
            t0 = time.perf_counter()
            subprocess.run(
                [sys.executable, "-c", WORKER_CODE, str(vdir / "src"), str(man_path), str(out_json), ver],
                check=True,
            )
            print(f"   ({ver} @ {commit} took {time.perf_counter() - t0:.1f}s)")
            all_rows.extend(json.loads(out_json.read_text()))

    # Save raw CSV
    csv_out = OUT_DIR / "ablation_5devices_trials.csv"
    with csv_out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    # Summarize by device, by config, and device x config (overall & color N=8 print e25/e27)
    devices = ["Xiaomi 2404ARN45A", "Xiaomi 23053RN02A", "realme RMX3990", "Samsung SM-A105F", "Samsung SM-A556E"]
    ver_names = [v for v, _ in VERSIONS]

    summary_by_device: dict[str, dict[str, Any]] = {}
    summary_8k_print: dict[str, dict[str, Any]] = {}
    summary_by_case: dict[str, dict[str, Any]] = {}

    for dev in devices:
        summary_by_device[dev] = {}
        summary_8k_print[dev] = {}
        for ver in ver_names:
            sub = [r for r in all_rows if r["device_model"] == dev and r["version"] == ver]
            ok = sum(1 for r in sub if r["success_lab"])
            lo, hi = wilson_ci_95(ok, len(sub))
            sers = [float(r["ser_lab"]) for r in sub if r["ser_lab"] != ""]
            summary_by_device[dev][ver] = {
                "ok": ok, "n": len(sub), "rate": round(ok / len(sub), 4) if sub else 0.0,
                "ci_lo": round(lo, 4), "ci_hi": round(hi, 4),
                "mean_ser": round(float(np.mean(sers)), 5) if sers else None,
            }
            sub8 = [r for r in sub if r["case_id"] in ("color_n8_print_e25_8k", "color_n8_print_e27_8k")]
            ok8 = sum(1 for r in sub8 if r["success_lab"])
            lo8, hi8 = wilson_ci_95(ok8, len(sub8))
            sers8 = [float(r["ser_lab"]) for r in sub8 if r["ser_lab"] != ""]
            summary_8k_print[dev][ver] = {
                "ok": ok8, "n": len(sub8), "rate": round(ok8 / len(sub8), 4) if sub8 else 0.0,
                "ci_lo": round(lo8, 4), "ci_hi": round(hi8, 4),
                "mean_ser": round(float(np.mean(sers8)), 5) if sers8 else None,
            }

    cases = sorted({r["case_id"] for r in all_rows})
    for cid in cases:
        summary_by_case[cid] = {}
        for ver in ver_names:
            sub = [r for r in all_rows if r["case_id"] == cid and r["version"] == ver]
            ok = sum(1 for r in sub if r["success_lab"])
            lo, hi = wilson_ci_95(ok, len(sub))
            sers = [float(r["ser_lab"]) for r in sub if r["ser_lab"] != ""]
            summary_by_case[cid][ver] = {
                "ok": ok, "n": len(sub), "rate": round(ok / len(sub), 4) if sub else 0.0,
                "ci_lo": round(lo, 4), "ci_hi": round(hi, 4),
                "mean_ser": round(float(np.mean(sers)), 5) if sers else None,
            }

    # Totals
    totals: dict[str, Any] = {}
    totals_8k_print: dict[str, Any] = {}
    for ver in ver_names:
        sub = [r for r in all_rows if r["version"] == ver]
        ok = sum(1 for r in sub if r["success_lab"])
        lo, hi = wilson_ci_95(ok, len(sub))
        totals[ver] = {"ok": ok, "n": len(sub), "rate": round(ok / len(sub), 4), "ci_lo": round(lo, 4), "ci_hi": round(hi, 4)}
        sub8 = [r for r in sub if r["case_id"] in ("color_n8_print_e25_8k", "color_n8_print_e27_8k")]
        ok8 = sum(1 for r in sub8 if r["success_lab"])
        lo8, hi8 = wilson_ci_95(ok8, len(sub8))
        totals_8k_print[ver] = {"ok": ok8, "n": len(sub8), "rate": round(ok8 / len(sub8), 4), "ci_lo": round(lo8, 4), "ci_hi": round(hi8, 4)}

    summary_json = OUT_DIR / "ablation_5devices_summary.json"
    summary_json.write_text(
        json.dumps(
            {
                "label": "Smartphone tested",
                "capture_medium": "screen",
                "generated_at": dt.datetime.now().astimezone().isoformat(),
                "commits": dict(VERSIONS),
                "total_xqr_photos": len(manifest),
                "totals_all_xqr": totals,
                "totals_color_n8_print_e25_e27": totals_8k_print,
                "by_device_all_xqr": summary_by_device,
                "by_device_color_n8_print_e25_e27": summary_8k_print,
                "by_case": summary_by_case,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n=== 5-Device Ablation: ALL XQR Photos (CIELAB, Smartphone tested) ===")
    print(f"{'Device':22s} {'v0.9.0':>16s} {'v0.9.1':>16s} {'v0.9.2':>16s}")
    for dev in devices:
        cols = []
        for ver in ver_names:
            d = summary_by_device[dev][ver]
            cols.append(f"{d['ok']:3d}/{d['n']:<3d} ({d['rate']*100:5.1f}%)")
        print(f"{dev:22s} {cols[0]:>16s} {cols[1]:>16s} {cols[2]:>16s}")
    print(f"{'POOLED TOTAL':22s} " + " ".join(f"{totals[v]['ok']:3d}/{totals[v]['n']:<3d} ({totals[v]['rate']*100:5.1f}%)" for v in ver_names))

    print("\n=== 5-Device Ablation: color_n8_print e25/e27 (8 KiB raw, CIELAB) ===")
    for dev in devices:
        cols = []
        for ver in ver_names:
            d = summary_8k_print[dev][ver]
            cols.append(f"{d['ok']:2d}/{d['n']:<2d} ({d['rate']*100:5.1f}%)")
        print(f"{dev:22s} {cols[0]:>16s} {cols[1]:>16s} {cols[2]:>16s}")
    print(f"{'POOLED TOTAL':22s} " + " ".join(f"{totals_8k_print[v]['ok']:2d}/{totals_8k_print[v]['n']:<2d} ({totals_8k_print[v]['rate']*100:5.1f}%)" for v in ver_names))

    # Chart: two-panel grouped bars (All XQR photos vs N=8 print e25/e27 across all 5 devices + Pooled)
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.8), sharey=True)
    x_labels = [d.replace(" ", "\n") for d in devices] + ["POOLED\nTOTAL"]
    x = np.arange(len(x_labels))
    w = 0.26
    colors = ["#8d99ae", "#457b9d", "#2a9d8f"]

    for ax, title, dev_dict, tot_dict in [
        (axes[0], "All XQR Captures (n=199 photos/version)", summary_by_device, totals),
        (axes[1], "Target 8 KiB: color N=8 print @ 25–27% ECC (n=50/version)", summary_8k_print, totals_8k_print),
    ]:
        for i, ver in enumerate(ver_names):
            vals = [dev_dict[d][ver]["rate"] * 100.0 for d in devices] + [tot_dict[ver]["rate"] * 100.0]
            bars = ax.bar(x + (i - 1) * w, vals, width=w, label=ver, color=colors[i], edgecolor="#222", linewidth=0.5)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 1.4, f"{v:.0f}%", ha="center", va="bottom", fontsize=6.5, fontweight="bold")
        ax.axvline(4.5, color="#666", linestyle="--", linewidth=0.9, alpha=0.6)
        ax.set_xticks(x)
        ax.set_xticklabels(x_labels, fontsize=7.6)
        ax.set_ylim(0, 114)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("Exact Recovery Rate — CIELAB (%)")
    axes[1].legend(loc="upper right", fontsize=8.5, frameon=True)
    fig.suptitle("5-Device Blind Decoder Ablation: v0.9.0 → v0.9.1 → v0.9.2 (Smartphone tested, screen)", fontsize=11.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    chart_path = GRAPHS_DIR / "ablation_5devices.png"
    fig.savefig(chart_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved:\n  {csv_out}\n  {summary_json}\n  {chart_path}")


if __name__ == "__main__":
    main()
