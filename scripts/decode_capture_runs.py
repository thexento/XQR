#!/usr/bin/env python3
"""Decode real smartphone capture folders (with metadata.txt + payload_hex)
and emit verified per-run CSV/JSON/MD reports under benchmarks/results/raw/smartphone/.

All results are strictly ``Smartphone tested`` (``capture_medium = "screen"``).
Ground-truth ``symbol`` is used strictly for post-decode SER diagnostics —
never influences decoding.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from PIL import ExifTags, Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xqr.decoder import decode_image
from xqr.encoder import encode_payload

OUT_DIR = ROOT / "benchmarks" / "results" / "raw" / "smartphone"


def wilson_ci_95(ok: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = ok / n
    d = 1.0 + (z * z) / n
    c = (p + (z * z) / (2.0 * n)) / d
    h = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def parse_metadata(path: Path) -> tuple[dict[str, str], dict[str, str], dict[str, str], list[dict[str, str]]]:
    header: dict[str, str] = {}
    device: dict[str, str] = {}
    run: dict[str, str] = {}
    trials: list[dict[str, str]] = []
    section = "header"
    cur_trial: dict[str, str] | None = None

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("==="):
            continue
        if line == "[device]":
            section = "device"
            continue
        if line == "[run]":
            section = "run"
            continue
        if line == "[trials]":
            section = "trials"
            continue
        if line.startswith("[trial ") and line.endswith("]"):
            if cur_trial is not None:
                trials.append(cur_trial)
            cur_trial = {}
            section = "trial"
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        if section == "header":
            header[k] = v
        elif section == "device":
            device[k] = v
        elif section == "run":
            run[k] = v
        elif section == "trial" and cur_trial is not None:
            cur_trial[k] = v

    if cur_trial is not None:
        trials.append(cur_trial)
    return header, device, run, trials


def extract_exif(path: Path) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        with Image.open(path) as im:
            out["image_w"], out["image_h"] = im.size
            exif = im.getexif()
            if not exif:
                return out
            tmap = {ExifTags.TAGS.get(k, str(k)): v for k, v in exif.items()}
            for k in ("Make", "Model", "DateTime", "Orientation"):
                if k in tmap:
                    out[k.lower()] = str(tmap[k])
            sub = exif.get_ifd(0x8769)
            if sub:
                smap = {ExifTags.TAGS.get(k, str(k)): v for k, v in sub.items()}
                if "ISOSpeedRatings" in smap:
                    out["iso"] = int(smap["ISOSpeedRatings"])
                if "ExposureTime" in smap:
                    out["exposure_s"] = str(smap["ExposureTime"])
                if "FocalLength" in smap:
                    out["focal_mm"] = str(smap["FocalLength"])
                if "FNumber" in smap:
                    out["f_number"] = str(smap["FNumber"])
    except Exception:
        pass
    return out


def decode_qr_zbar(path: Path) -> tuple[bool, bytes | None, float, str]:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(["zbarimg", "--raw", "-q", str(path)], capture_output=True, timeout=20)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode == 0 and proc.stdout:
            data = proc.stdout[:-1] if proc.stdout.endswith(b"\n") else proc.stdout
            return True, data, dt_ms, ""
        return False, None, dt_ms, "zbarimg did not detect QR code"
    except Exception as exc:
        return False, None, (time.perf_counter() - t0) * 1000.0, str(exc)


def _process_trial(run_dir: Path, device: dict[str, str], run_info: dict[str, str], tr: dict[str, str]) -> dict[str, Any]:
    idx = int(tr["idx"])
    cid = tr["case_id"]
    kind = tr["kind"]
    states = int(tr["states"])
    ecc_pct = int(tr["ecc_pct"])
    color_family = tr["color_family"]
    enc_fam = tr.get("encode_color_family") or ("print" if color_family == "none" else color_family)
    payload = bytes.fromhex(tr["payload_hex"])
    photo_name = tr.get("photo_file", "")
    capture_ms = float(tr["capture_ms"]) if tr.get("capture_ms") else -1.0

    base = {
        "idx": idx,
        "label": "Smartphone tested",
        "capture_medium": run_info.get("capture_medium", "screen"),
        "device_model": f"{device.get('manufacturer', '')} {device.get('model', '')}".strip(),
        "android_version": device.get("android_version", ""),
        "case_id": cid,
        "kind": kind,
        "states": states,
        "color_family": color_family,
        "ecc_pct": ecc_pct,
        "payload_bytes": len(payload),
        "repeat_idx": int(tr["repeat_idx"]),
        "photo_file": photo_name,
    }

    if not photo_name or not (run_dir / photo_name).exists():
        return {
            **base,
            "success": False,
            "ser": -1.0,
            "success_rgb": "",
            "ser_rgb": "",
            "rs_failed_blocks": -1,
            "rs_corrected_bytes": -1,
            "detect_method": "",
            "capture_ms": round(capture_ms, 1),
            "decode_ms": -1.0,
            "exif_iso": "",
            "exif_exposure": "",
            "exif_res": "",
            "error": tr.get("error") or "missing photo",
        }

    photo_path = run_dir / photo_name
    exif = extract_exif(photo_path)

    if kind == "qr_v40_baseline":
        ok, got, dec_ms, err = decode_qr_zbar(photo_path)
        success = bool(ok and got == payload)
        return {
            **base,
            "success": success,
            "ser": -1.0,
            "success_rgb": "",
            "ser_rgb": "",
            "rs_failed_blocks": -1,
            "rs_corrected_bytes": -1,
            "detect_method": "zbarimg",
            "capture_ms": round(capture_ms, 1),
            "decode_ms": round(dec_ms, 1),
            "exif_iso": exif.get("iso", ""),
            "exif_exposure": exif.get("exposure_s", ""),
            "exif_res": f"{exif.get('image_w', '')}x{exif.get('image_h', '')}" if "image_w" in exif else "",
            "error": err if not success else "",
        }

    # Build ground-truth EncodedSymbol purely for post-decode SER diagnostics.
    sym = encode_payload(
        payload,
        states=states,
        kind=kind,
        ecc_pct=ecc_pct,
        compression="none",
        color_family=enc_fam,
        scale=4,
    )
    res_lab = decode_image(str(photo_path), truth=sym, color_space="lab")
    ok_lab = bool(res_lab.success and res_lab.payload == payload)
    ser_lab = float(res_lab.stats.get("symbol_error_rate", -1.0))
    rs = res_lab.stats.get("rs", {})

    success_rgb: bool | str = ""
    ser_rgb: float | str = ""
    if kind == "color":
        res_rgb = decode_image(str(photo_path), truth=sym, color_space="rgb")
        success_rgb = bool(res_rgb.success and res_rgb.payload == payload)
        ser_rgb = round(float(res_rgb.stats.get("symbol_error_rate", -1.0)), 6)

    return {
        **base,
        "success": ok_lab,
        "ser": round(ser_lab, 6) if ser_lab >= 0 else -1.0,
        "success_rgb": success_rgb,
        "ser_rgb": ser_rgb,
        "rs_failed_blocks": int(rs.get("failed_blocks", -1)),
        "rs_corrected_bytes": int(rs.get("total_corrected_bytes", -1)),
        "detect_method": res_lab.detection_method or "",
        "capture_ms": round(capture_ms, 1),
        "decode_ms": round(res_lab.decode_time_ms, 1),
        "exif_iso": exif.get("iso", ""),
        "exif_exposure": exif.get("exposure_s", ""),
        "exif_res": f"{exif.get('image_w', '')}x{exif.get('image_h', '')}" if "image_w" in exif else "",
        "error": res_lab.error or "",
    }


def decode_run(run_dir: Path, workers: int = 4) -> dict[str, Any]:
    meta_path = run_dir / "metadata.txt"
    header, device, run_info, trials = parse_metadata(meta_path)
    run_name = header.get("run_name", run_dir.name)
    t0 = time.perf_counter()
    print(
        f"\nDecoding {run_name} ({device.get('manufacturer')} {device.get('model')}, "
        f"Android {device.get('android_version')}, {run_info.get('n_photos_captured')}/{len(trials)} photos)...",
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda tr: _process_trial(run_dir, device, run_info, tr), trials))
    rows.sort(key=lambda r: r["idx"])
    clean_rows = [{k: v for k, v in r.items() if k != "idx"} for r in rows]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUT_DIR / f"{run_name}_trials.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(clean_rows[0].keys()))
        w.writeheader()
        w.writerows(clean_rows)

    groups: dict[str, list[dict[str, Any]]] = {}
    for r in clean_rows:
        if r["photo_file"]:  # exclude missing capture timeouts from decode pass-rate denominator
            groups.setdefault(r["case_id"], []).append(r)

    summary_rows: list[dict[str, Any]] = []
    for cid, items in groups.items():
        n = len(items)
        ok = sum(1 for r in items if r["success"])
        lo, hi = wilson_ci_95(ok, n)
        sers = [r["ser"] for r in items if r["ser"] >= 0]
        dec_ms = [r["decode_ms"] for r in items if r["decode_ms"] >= 0]
        rgb_items = [r for r in items if r["success_rgb"] != ""]
        rgb_ok = sum(1 for r in rgb_items if r["success_rgb"] is True)
        rgb_sers = [float(r["ser_rgb"]) for r in rgb_items if float(r["ser_rgb"]) >= 0]
        summary_rows.append(
            {
                "label": "Smartphone tested",
                "capture_medium": "screen",
                "case_id": cid,
                "kind": items[0]["kind"],
                "states": items[0]["states"],
                "color_family": items[0]["color_family"],
                "ecc_pct": items[0]["ecc_pct"],
                "payload_bytes": items[0]["payload_bytes"],
                "n_captured": n,
                "n_pass_lab": ok,
                "pass_rate_lab": round(ok / n, 4),
                "ci95_lab": [round(lo, 4), round(hi, 4)],
                "ser_lab_mean": round(float(np.mean(sers)), 6) if sers else -1.0,
                "n_pass_rgb": rgb_ok if rgb_items else None,
                "ser_rgb_mean": round(float(np.mean(rgb_sers)), 6) if rgb_sers else None,
                "decode_ms_mean": round(float(np.mean(dec_ms)), 1) if dec_ms else -1.0,
            }
        )

    captured_rows = [r for r in clean_rows if r["photo_file"]]
    xqr_cap = [r for r in captured_rows if r["kind"] != "qr_v40_baseline"]
    fc = sum(1 for r in xqr_cap if r["detect_method"] == "finder-contours")
    isos = sorted({str(r["exif_iso"]) for r in captured_rows if r["exif_iso"] != ""})
    exps = sorted({str(r["exif_exposure"]) for r in captured_rows if r["exif_exposure"] != ""})
    ress = sorted({str(r["exif_res"]) for r in captured_rows if r["exif_res"] != ""})

    meta_out = {
        "label": "Smartphone tested",
        "capture_medium": "screen",
        "run_name": run_name,
        "decoded_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "decoder_version": "0.9.1",
        "device": device,
        "timestamp_utc_start": header.get("timestamp_utc_start"),
        "n_planned": len(clean_rows),
        "n_captured": len(captured_rows),
        "n_missing": len(clean_rows) - len(captured_rows),
        "xqr_captured": len(xqr_cap),
        "xqr_finder_contours": fc,
        "exif_res": ress,
        "exif_iso": isos,
        "exif_exposure": exps,
        "summary": summary_rows,
    }
    (OUT_DIR / f"{run_name}_summary.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")

    lines = [
        f"# Smartphone Screen-Capture Report — {device.get('manufacturer')} `{device.get('model')}`",
        "",
        f"> **Label**: **`Smartphone tested`** (`capture_medium = screen`). **Decoder**: `v0.9.1`.",
        f"> **Run**: `{run_name}` | **Android**: `{device.get('android_version')}` (SDK `{device.get('sdk')}`).",
        f"> **Captured**: `{len(captured_rows)}/{len(clean_rows)}` (`{meta_out['n_missing']}` missed) | **XQR finder detection**: `{fc}/{len(xqr_cap)}`.",
        f"> **EXIF**: res `{', '.join(ress)}`, ISO `{', '.join(isos)}`, exposure `{', '.join(exps)}` s.",
        "",
        "| Case | Payload | Captured | LAB (`k/n`) | Wilson 95% CI | Mean SER (LAB) | RGB (`k/n`) | Mean SER (RGB) | Mean dec (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summary_rows:
        lo, hi = s["ci95_lab"]
        ser_s = f"{s['ser_lab_mean']:.5f}" if s["ser_lab_mean"] >= 0 else "—"
        rgb_k = f"{s['n_pass_rgb']}/{s['n_captured']}" if s["n_pass_rgb"] is not None else "—"
        rgb_s = f"{s['ser_rgb_mean']:.5f}" if s["ser_rgb_mean"] is not None else "—"
        lines.append(
            f"| `{s['case_id']}` | {s['payload_bytes']:,} B | {s['n_captured']} | "
            f"{s['n_pass_lab']}/{s['n_captured']} ({s['pass_rate_lab']*100:.0f}%) | "
            f"[{lo*100:.1f}%, {hi*100:.1f}%] | {ser_s} | {rgb_k} | {rgb_s} | {s['decode_ms_mean']:.0f} |"
        )
    (OUT_DIR / f"{run_name}_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    dt_s = time.perf_counter() - t0
    print(f"  done in {dt_s:.1f}s | XQR finder={fc}/{len(xqr_cap)} | EXIF res={ress} iso={isos}", flush=True)
    for s in summary_rows:
        rgb_note = f" | RGB {s['n_pass_rgb']}/{s['n_captured']} ({s['ser_rgb_mean']:.4f})" if s["n_pass_rgb"] is not None else ""
        print(f"    {s['case_id']:24s} LAB {s['n_pass_lab']}/{s['n_captured']} ({s['ser_lab_mean']:.4f}){rgb_note}", flush=True)
    return meta_out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("captures_root", help="Directory containing smartphone capture run folders.")
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()

    root = Path(args.captures_root)
    run_dirs = sorted(d for d in root.iterdir() if d.is_dir() and (d / "metadata.txt").exists())
    if not run_dirs:
        raise SystemExit(f"No capture folders with metadata.txt found in {root}")
    for d in run_dirs:
        decode_run(d, workers=args.workers)


if __name__ == "__main__":
    main()
