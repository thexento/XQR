#!/usr/bin/env python3
"""Automated USB + ADB smartphone capture & decode benchmark for XQR.

Workflow:
  1. Verifies an Android device is connected via ``adb`` and reads device metadata.
  2. Launches the stock Camera app on the phone (``STILL_IMAGE_CAMERA``).
  3. Opens a crisp full-screen-friendly ``tkinter`` window on the laptop displaying
     each XQR symbol (or traditional QR V40 baseline) on a pure white background.
  4. Waits ``--settle`` seconds for screen refresh & autofocus, triggers the phone
     shutter via ``adb`` (``KEYCODE_CAMERA`` / ``KEYCODE_VOLUME_UP`` / tap / manual),
     waits for the newest JPEG in ``/sdcard/DCIM/Camera/``, and pulls it over USB.
  5. Decodes the REAL smartphone JPEG with ``decode_image()`` (or ``zbarimg`` for
     QR V40 baseline), extracts EXIF metadata (ISO, exposure, focal length, size),
     logs exact metrics, and advances automatically to the next symbol.
  6. Writes CSV/JSON results + Wilson 95% CIs + Markdown summary report labelled
     strictly ``Smartphone tested`` (with ``capture_medium = "screen"``).

Safety:
  - Pulled JPEGs are stored under ``benchmarks/datasets/generated/smartphone_captures/``
    (gitignored) so the repo is never bloated with multi-MB photos.
  - Nothing on the phone is deleted unless ``--delete-pulled`` is explicitly passed.

Controls inside the laptop window:
  - ``Space``: pause / resume auto-advance
  - ``Enter`` / ``Right``: trigger capture immediately (or skip wait)
  - ``Escape`` / ``q``: stop early and still save all collected results
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import math
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import segno
from PIL import ExifTags, Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xqr.capacity import block_geometry, capacity_report
from xqr.decoder import decode_image
from xqr.encoder import EncodedSymbol, encode_payload

DEFAULT_CAPTURES_DIR = ROOT / "benchmarks" / "datasets" / "generated" / "smartphone_captures"
RESULTS_DIR = ROOT / "benchmarks" / "results"
CAMERA_DIR = "/sdcard/DCIM/Camera"

SHUTTER_KEYS = {
    "camera": "27",       # KEYCODE_CAMERA
    "volume_up": "24",    # KEYCODE_VOLUME_UP
    "volume_down": "25",  # KEYCODE_VOLUME_DOWN
    "enter": "66",        # KEYCODE_ENTER
}


def wilson_ci_95(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def run_adb(*args: str, timeout: float = 20.0, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["adb", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=check,
    )


def get_device_info() -> dict[str, str]:
    proc = run_adb("devices", check=True)
    devices = [
        line.split()[0]
        for line in proc.stdout.splitlines()[1:]
        if line.strip() and "\tdevice" in line
    ]
    if not devices:
        raise RuntimeError("No authorized Android device found via `adb devices`. Check USB debugging.")
    serial = devices[0]

    def _prop(name: str) -> str:
        r = run_adb("-s", serial, "shell", "getprop", name, check=False)
        return r.stdout.strip()

    return {
        "serial": serial,
        "manufacturer": _prop("ro.product.manufacturer"),
        "model": _prop("ro.product.model"),
        "device": _prop("ro.product.device"),
        "android_version": _prop("ro.build.version.release"),
        "sdk": _prop("ro.build.version.sdk"),
    }


def launch_camera_app(serial: str) -> None:
    run_adb(
        "-s",
        serial,
        "shell",
        "am",
        "start",
        "-a",
        "android.media.action.STILL_IMAGE_CAMERA",
        check=False,
    )


def list_camera_files(serial: str, camera_dir: str = CAMERA_DIR) -> set[str]:
    """Return filenames currently in the phone's DCIM/Camera directory."""
    r = run_adb("-s", serial, "shell", "ls", "-1", camera_dir, check=False)
    if r.returncode != 0:
        return set()
    return {
        line.strip()
        for line in r.stdout.splitlines()
        if line.strip().lower().endswith((".jpg", ".jpeg", ".png"))
    }


def remote_file_size(serial: str, remote_path: str) -> int:
    r = run_adb("-s", serial, "shell", "stat", "-c", "%s", remote_path, check=False)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return -1


def trigger_shutter(
    serial: str,
    mode: str,
    tap_xy: tuple[int, int] | None = None,
) -> None:
    if mode in SHUTTER_KEYS:
        run_adb("-s", serial, "shell", "input", "keyevent", SHUTTER_KEYS[mode], check=True)
    elif mode == "tap":
        if tap_xy is None:
            raise ValueError("--shutter tap requires --tap-xy X,Y")
        run_adb("-s", serial, "shell", "input", "tap", str(tap_xy[0]), str(tap_xy[1]), check=True)
    elif mode == "manual":
        # User presses the phone shutter manually; we just wait for the new file.
        pass
    else:
        raise ValueError(f"unknown shutter mode: {mode}")


def wait_for_new_photo(
    serial: str,
    before: set[str],
    camera_dir: str = CAMERA_DIR,
    timeout_s: float = 12.0,
) -> str | None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        after = list_camera_files(serial, camera_dir)
        new_files = sorted(after - before)
        if new_files:
            # Prefer the newest non-pending JPEG (ignore .pending-* temp files).
            candidates = [f for f in new_files if not f.startswith(".")]
            if candidates:
                name = candidates[-1]
                remote_path = f"{camera_dir}/{name}"
                # Wait until file size stabilizes (camera finished flushing JPEG).
                prev_sz = -1
                for _ in range(15):
                    sz = remote_file_size(serial, remote_path)
                    if sz > 50_000 and sz == prev_sz:
                        return remote_path
                    prev_sz = sz
                    time.sleep(0.15)
                if prev_sz > 10_000:
                    return remote_path
        time.sleep(0.20)
    return None


def pull_photo(serial: str, remote_path: str, local_path: Path, delete_remote: bool = False) -> None:
    local_path.parent.mkdir(parents=True, exist_ok=True)
    run_adb("-s", serial, "pull", remote_path, str(local_path), timeout=30.0, check=True)
    if delete_remote:
        run_adb("-s", serial, "shell", "rm", "-f", remote_path, check=False)


def extract_exif_summary(path: Path) -> dict[str, Any]:
    """Read real smartphone camera EXIF metadata without crashing on missing tags."""
    out: dict[str, Any] = {}
    try:
        with Image.open(path) as im:
            out["image_w"], out["image_h"] = im.size
            raw_exif = im.getexif()
            if not raw_exif:
                return out
            tag_map = {ExifTags.TAGS.get(k, str(k)): v for k, v in raw_exif.items()}
            for key in ("Make", "Model", "DateTime", "Orientation"):
                if key in tag_map:
                    out[key.lower()] = str(tag_map[key])
            # Sub-IFD Exif (ISO, ExposureTime, FocalLength, FNumber)
            sub = raw_exif.get_ifd(0x8769)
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


def decode_qr_with_zbar(photo_path: Path) -> tuple[bool, bytes | None, float, str]:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            ["zbarimg", "--raw", "-q", str(photo_path)],
            capture_output=True,
            timeout=20,
        )
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode == 0 and proc.stdout:
            data = proc.stdout[:-1] if proc.stdout.endswith(b"\n") else proc.stdout
            return True, data, dt_ms, ""
        return False, None, dt_ms, "zbarimg did not detect QR code"
    except Exception as exc:
        return False, None, (time.perf_counter() - t0) * 1000.0, str(exc)


@dataclass
class TestCase:
    case_id: str
    kind: str
    states: int
    ecc_pct: int
    color_family: str
    payload: bytes
    image_rgb: np.ndarray
    symbol: EncodedSymbol | None  # None for QR V40 baseline
    repeat_idx: int
    data_capacity_bytes: int


def build_suite(suite: str, repeats: int, seed_base: int = 9000) -> list[TestCase]:
    """Build an ordered list of real-screen smartphone test cases."""
    def _cap(states: int, ecc: int) -> int:
        return block_geometry(capacity_report(states, "grayscale").raw_bytes, ecc).data_bytes

    def _xqr(case_id: str, kind: str, states: int, ecc: int, fam: str, plen: int, scale: int, rep: int, seed: int) -> TestCase:
        rng = np.random.default_rng(seed)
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
        return TestCase(
            case_id=case_id,
            kind=kind,
            states=states,
            ecc_pct=ecc,
            color_family=fam if kind == "color" else "none",
            payload=payload,
            image_rgb=sym.image,
            symbol=sym,
            repeat_idx=rep,
            data_capacity_bytes=sym.capacity_bytes,
        )

    def _qr_v40(ec: str, cap: int, rep: int) -> TestCase:
        payload = (f"QR-V40-{ec}-R{rep}-" * (cap // 12 + 1)).encode("ascii")[:cap]
        qr = segno.make(payload, version=40, error=ec.lower(), mode="byte", boost_error=False)
        buf = io.BytesIO()
        qr.save(buf, kind="png", scale=4, border=4)
        buf.seek(0)
        img = np.array(Image.open(buf).convert("RGB"), dtype=np.uint8)
        return TestCase(
            case_id=f"qr_v40_{ec.lower()}",
            kind="qr_v40_baseline",
            states=2,
            ecc_pct={"L": 7, "M": 15, "Q": 25, "H": 30}[ec],
            color_family="none",
            payload=payload,
            image_rgb=img,
            symbol=None,
            repeat_idx=rep,
            data_capacity_bytes=cap,
        )

    if suite == "quick":
        specs = [
            ("qr_v40_l", None),
            ("binary_n2_e15", ("binary", 2, 15, "print", _cap(2, 15), 4)),
            ("gray_n4_e15", ("grayscale", 4, 15, "print", _cap(4, 15), 4)),
            ("gray_n6_e15_8k", ("grayscale", 6, 15, "print", 8192, 4)),
            ("color_n6_print_e15_8k", ("color", 6, 15, "print", 8192, 4)),
            ("color_n8_print_e25_8k", ("color", 8, 25, "print", 8192, 4)),
            ("color_n8_maxsep_e25_8k", ("color", 8, 25, "maxsep", 8192, 4)),
        ]
    elif suite == "full":
        specs = [
            ("qr_v40_l", None),
            ("qr_v40_m", None),
            ("binary_n2_e15", ("binary", 2, 15, "print", _cap(2, 15), 4)),
            ("gray_n4_e15", ("grayscale", 4, 15, "print", _cap(4, 15), 4)),
            ("gray_n6_e15_8k", ("grayscale", 6, 15, "print", 8192, 4)),
            ("gray_n8_e15_8k", ("grayscale", 8, 15, "print", 8192, 4)),
            ("color_n6_print_e15_8k", ("color", 6, 15, "print", 8192, 4)),
            ("color_n6_maxsep_e15_8k", ("color", 6, 15, "maxsep", 8192, 4)),
            ("color_n8_print_e15_8k", ("color", 8, 15, "print", 8192, 4)),
            ("color_n8_print_e25_8k", ("color", 8, 25, "print", 8192, 4)),
            ("color_n8_maxsep_e15_8k", ("color", 8, 15, "maxsep", 8192, 4)),
            ("color_n8_maxsep_e25_8k", ("color", 8, 25, "maxsep", 8192, 4)),
            ("shape_n4_e15", ("shape", 4, 15, "print", _cap(4, 15), 10)),
            ("hybrid_n8_e15_8k", ("hybrid", 8, 15, "print", 8192, 10)),
        ]
    elif suite == "8k":
        specs = [
            ("gray_n6_e15_8k", ("grayscale", 6, 15, "print", 8192, 4)),
            ("color_n6_print_e15_8k", ("color", 6, 15, "print", 8192, 4)),
            ("color_n6_maxsep_e15_8k", ("color", 6, 15, "maxsep", 8192, 4)),
            ("color_n8_print_e25_8k", ("color", 8, 25, "print", 8192, 4)),
            ("color_n8_maxsep_e25_8k", ("color", 8, 25, "maxsep", 8192, 4)),
        ]
    else:
        raise ValueError(f"unknown suite: {suite}")

    cases: list[TestCase] = []
    idx = 0
    for rep in range(1, repeats + 1):
        for cid, cfg in specs:
            if cfg is None:
                ec = "L" if cid.endswith("_l") else "M"
                cap = 2953 if ec == "L" else 2331
                cases.append(_qr_v40(ec, cap, rep))
            else:
                kind, states, ecc, fam, plen, scale = cfg
                cases.append(_xqr(cid, kind, states, ecc, fam, plen, scale, rep, seed_base + idx * 17))
            idx += 1
    return cases


def write_outputs(
    run_dir: Path,
    device: dict[str, str],
    args: argparse.Namespace,
    rows: list[dict[str, Any]],
    save_prefix: str,
) -> tuple[Path, Path, Path]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = RESULTS_DIR / f"{save_prefix}_trials.csv"
    json_path = RESULTS_DIR / f"{save_prefix}_summary.json"
    md_path = RESULTS_DIR / f"{save_prefix}_REPORT.md"

    if rows:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(r["case_id"], []).append(r)

    summary_rows: list[dict[str, Any]] = []
    for cid, items in groups.items():
        n = len(items)
        ok = sum(1 for r in items if r["success"])
        lo, hi = wilson_ci_95(ok, n)
        sers = [r["ser"] for r in items if r["ser"] >= 0]
        cap_ms = [r["capture_ms"] for r in items if r["capture_ms"] >= 0]
        dec_ms = [r["decode_ms"] for r in items if r["decode_ms"] >= 0]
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
                "n_trials": n,
                "n_pass": ok,
                "pass_rate": round(ok / n, 4),
                "ci95_low": round(lo, 4),
                "ci95_high": round(hi, 4),
                "ser_mean": round(float(np.mean(sers)), 6) if sers else -1.0,
                "capture_ms_mean": round(float(np.mean(cap_ms)), 1) if cap_ms else -1.0,
                "decode_ms_mean": round(float(np.mean(dec_ms)), 1) if dec_ms else -1.0,
            }
        )

    payload_json = {
        "label": "Smartphone tested",
        "capture_medium": "screen",
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "device": device,
        "suite": args.suite,
        "repeats": args.repeats,
        "shutter_mode": args.shutter,
        "settle_s": args.settle,
        "captures_dir": str(run_dir),
        "n_total_trials": len(rows),
        "summary": summary_rows,
    }
    json_path.write_text(json.dumps(payload_json, indent=2), encoding="utf-8")

    lines = [
        "# Smartphone Screen-Capture Benchmark Report",
        "",
        f"> **Label**: **`Smartphone tested`** (`capture_medium = screen` — NOT printed paper).",
        f"> **Device**: {device['manufacturer']} `{device['model']}` (Android `{device['android_version']}`, SDK `{device['sdk']}`).",
        f"> **Timestamp**: `{payload_json['timestamp_utc']}` | **Suite**: `{args.suite}` | **Repeats**: `{args.repeats}` | **Shutter**: `{args.shutter}`.",
        "",
        "| Case | Kind | States | ECC | Payload | Pass (`k/n`) | Pass rate | Wilson 95% CI | Mean SER | Mean capture (ms) | Mean decode (ms) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summary_rows:
        ser_str = f"{s['ser_mean']:.5f}" if s["ser_mean"] >= 0 else "—"
        lines.append(
            f"| `{s['case_id']}` | `{s['kind']}` | {s['states']} | {s['ecc_pct']}% | "
            f"{s['payload_bytes']:,} B | {s['n_pass']}/{s['n_trials']} | "
            f"{s['pass_rate']*100:.1f}% | [{s['ci95_low']*100:.1f}%, {s['ci95_high']*100:.1f}%] | "
            f"{ser_str} | {s['capture_ms_mean']:.0f} | {s['decode_ms_mean']:.0f} |"
        )
    lines.extend(
        [
            "",
            "> **Note on scope**: These measurements come from a real smartphone camera photographing a laptop screen.",
            "> They capture real lens optics, Bayer CFA, autofocus, moiré/display subpixels, ISP sharpening, and JPEG encoding,",
            "> **not** paper/ink CMYK gamut, dot gain, or printed-surface glare.",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return csv_path, json_path, md_path


class SmartphoneBenchApp:
    def __init__(self, args: argparse.Namespace, device: dict[str, str], cases: list[TestCase], run_dir: Path) -> None:
        self.args = args
        self.device = device
        self.cases = cases
        self.run_dir = run_dir
        self.rows: list[dict[str, Any]] = []
        self.idx = 0
        self.paused = False
        self.stop_requested = False
        self.capture_now = False
        self._photo_ref: ImageTk.PhotoImage | None = None

        self.root = tk.Tk()
        self.root.title(f"XQR Smartphone Bench — {device['manufacturer']} {device['model']}")
        self.root.configure(bg="white")
        # Size comfortably inside the laptop display with bright white margins.
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.display_side = max(360, min(sw - 120, sh - 160))
        if args.display_px:
            self.display_side = min(self.display_side, args.display_px)
        self.root.geometry(f"{sw - 40}x{sh - 60}+20+20")

        self.status_var = tk.StringVar(value="Starting...")
        self.sub_var = tk.StringVar(value="Space=Pause  |  Enter=Capture now  |  Esc/Q=Stop & Save")

        # Keep status bar compact at bottom, completely outside the white quiet zone.
        self.img_label = tk.Label(self.root, bg="white", bd=0)
        self.img_label.pack(expand=True, fill="both")

        footer = tk.Frame(self.root, bg="#111827")
        footer.pack(fill="x", side="bottom")
        tk.Label(footer, textvariable=self.status_var, fg="#f9fafb", bg="#111827", font=("Monospace", 12, "bold"), pady=6).pack()
        tk.Label(footer, textvariable=self.sub_var, fg="#9ca3af", bg="#111827", font=("Monospace", 9), pady=2).pack()

        self.root.bind("<space>", lambda _e: self._toggle_pause())
        self.root.bind("<Return>", lambda _e: self._trigger_now())
        self.root.bind("<Right>", lambda _e: self._trigger_now())
        self.root.bind("<Escape>", lambda _e: self._stop())
        self.root.bind("q", lambda _e: self._stop())
        self.root.protocol("WM_DELETE_WINDOW", self._stop)

    def _toggle_pause(self) -> None:
        self.paused = not self.paused
        self.sub_var.set("PAUSED — Space to resume | Esc/Q to save & quit" if self.paused else "Space=Pause  |  Enter=Capture now  |  Esc/Q=Stop & Save")

    def _trigger_now(self) -> None:
        self.capture_now = True

    def _stop(self) -> None:
        self.stop_requested = True

    def _show_case(self, case: TestCase) -> None:
        im = Image.fromarray(case.image_rgb, mode="RGB")
        # Integer-friendly crisp resize using NEAREST so module edges stay razor sharp.
        if max(im.size) != self.display_side:
            im = im.resize((self.display_side, self.display_side), resample=Image.NEAREST)
        self._photo_ref = ImageTk.PhotoImage(im)
        self.img_label.configure(image=self._photo_ref)
        self.root.update_idletasks()
        self.root.update()

    def _sleep_responsive(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self.stop_requested and not self.capture_now:
            while self.paused and not self.stop_requested:
                self.root.update()
                time.sleep(0.05)
            self.root.update()
            time.sleep(0.04)

    def run(self) -> list[dict[str, Any]]:
        if not self.args.no_launch_camera:
            self.status_var.set(f"Launching Camera app on {self.device['manufacturer']} {self.device['model']}...")
            self.root.update()
            launch_camera_app(self.device["serial"])
            time.sleep(2.0)

        # Countdown so the user can position the phone steadily before shot 1.
        self._show_case(self.cases[0])
        for sec in range(self.args.countdown, 0, -1):
            if self.stop_requested:
                break
            self.status_var.set(f"Position phone in front of screen — starting in {sec}s (Space to pause)")
            self._sleep_responsive(1.0)

        for idx, case in enumerate(self.cases, start=1):
            if self.stop_requested:
                break
            self.capture_now = False
            self._show_case(case)
            self.status_var.set(
                f"[{idx}/{len(self.cases)}] {case.case_id} ({len(case.payload):,} B, ECC {case.ecc_pct}%) — settling {self.args.settle:.1f}s..."
            )
            self._sleep_responsive(self.args.settle)
            if self.stop_requested:
                break

            before = list_camera_files(self.device["serial"], self.args.camera_dir)
            self.status_var.set(f"[{idx}/{len(self.cases)}] {case.case_id} — capturing via adb ({self.args.shutter})...")
            self.root.update()

            t_cap = time.perf_counter()
            remote_path: str | None = None
            try:
                trigger_shutter(self.device["serial"], self.args.shutter, self.args.tap_xy)
                remote_path = wait_for_new_photo(
                    self.device["serial"],
                    before,
                    camera_dir=self.args.camera_dir,
                    timeout_s=self.args.photo_timeout,
                )
            except Exception as exc:
                print(f"[{idx}/{len(self.cases)}] capture error: {exc}", flush=True)
            capture_ms = (time.perf_counter() - t_cap) * 1000.0

            if remote_path is None:
                msg = f"NO PHOTO received ({self.args.photo_timeout:.0f}s timeout) — try --shutter volume_up or tap"
                self.status_var.set(f"[{idx}/{len(self.cases)}] {case.case_id} — {msg}")
                print(f"[{idx}/{len(self.cases)}] {case.case_id}: {msg}", flush=True)
                self.rows.append(
                    {
                        "label": "Smartphone tested",
                        "capture_medium": "screen",
                        "device_model": f"{self.device['manufacturer']} {self.device['model']}",
                        "android_version": self.device["android_version"],
                        "case_id": case.case_id,
                        "kind": case.kind,
                        "states": case.states,
                        "color_family": case.color_family,
                        "ecc_pct": case.ecc_pct,
                        "payload_bytes": len(case.payload),
                        "repeat_idx": case.repeat_idx,
                        "photo_file": "",
                        "success": False,
                        "ser": -1.0,
                        "rs_failed_blocks": -1,
                        "rs_corrected_bytes": -1,
                        "detect_method": "",
                        "capture_ms": round(capture_ms, 1),
                        "decode_ms": -1.0,
                        "exif_iso": "",
                        "exif_exposure": "",
                        "exif_res": "",
                        "error": msg,
                    }
                )
                self._sleep_responsive(0.8)
                continue

            local_path = self.run_dir / f"{idx:03d}_{case.case_id}_r{case.repeat_idx}.jpg"
            self.status_var.set(f"[{idx}/{len(self.cases)}] {case.case_id} — pulling & decoding...")
            self.root.update()
            pull_photo(self.device["serial"], remote_path, local_path, delete_remote=self.args.delete_pulled)
            exif = extract_exif_summary(local_path)

            if case.symbol is None:
                ok, got, decode_ms, err = decode_qr_with_zbar(local_path)
                success = bool(ok and got == case.payload)
                ser = -1.0
                rs_failed = -1
                rs_corr = -1
                det_method = "zbarimg"
            else:
                res = decode_image(str(local_path), truth=case.symbol)
                success = bool(res.success and res.payload == case.payload)
                decode_ms = res.decode_time_ms
                err = res.error or ""
                ser = float(res.stats.get("symbol_error_rate", -1.0))
                rs = res.stats.get("rs", {})
                rs_failed = int(rs.get("failed_blocks", -1))
                rs_corr = int(rs.get("total_corrected_bytes", -1))
                det_method = res.detection_method or ""

            tag = "PASS" if success else "FAIL"
            self.status_var.set(
                f"[{idx}/{len(self.cases)}] {case.case_id} — {tag}  "
                f"(cap {capture_ms:.0f} ms | dec {decode_ms:.0f} ms | SER {ser:.5f})"
            )
            print(
                f"[{idx:02d}/{len(self.cases):02d}] {case.case_id:24s} {tag:4s} "
                f"cap={capture_ms:6.0f}ms dec={decode_ms:6.0f}ms ser={ser:.5f} {err}",
                flush=True,
            )
            self.rows.append(
                {
                    "label": "Smartphone tested",
                    "capture_medium": "screen",
                    "device_model": f"{self.device['manufacturer']} {self.device['model']}",
                    "android_version": self.device["android_version"],
                    "case_id": case.case_id,
                    "kind": case.kind,
                    "states": case.states,
                    "color_family": case.color_family,
                    "ecc_pct": case.ecc_pct,
                    "payload_bytes": len(case.payload),
                    "repeat_idx": case.repeat_idx,
                    "photo_file": local_path.name,
                    "success": success,
                    "ser": round(ser, 6) if ser >= 0 else -1.0,
                    "rs_failed_blocks": rs_failed,
                    "rs_corrected_bytes": rs_corr,
                    "detect_method": det_method,
                    "capture_ms": round(capture_ms, 1),
                    "decode_ms": round(decode_ms, 1),
                    "exif_iso": exif.get("iso", ""),
                    "exif_exposure": exif.get("exposure_s", ""),
                    "exif_res": f"{exif.get('image_w','')}x{exif.get('image_h','')}" if "image_w" in exif else "",
                    "error": err,
                }
            )
            self._sleep_responsive(0.5)

        try:
            self.root.destroy()
        except Exception:
            pass
        return self.rows


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Automated USB+ADB smartphone XQR screen-capture benchmark.")
    p.add_argument("--suite", choices=["quick", "8k", "full"], default="quick", help="Which test set to run.")
    p.add_argument("--repeats", type=int, default=3, help="Number of passes through the suite.")
    p.add_argument(
        "--shutter",
        choices=["camera", "volume_up", "volume_down", "enter", "tap", "manual"],
        default="volume_up",
        help="How to trigger the phone shutter over adb (volume_up works on most Xiaomi/Android cameras).",
    )
    p.add_argument("--tap-xy", type=str, default=None, help="Screen coords X,Y for --shutter tap.")
    p.add_argument("--settle", type=float, default=1.4, help="Seconds to wait after displaying each symbol.")
    p.add_argument("--countdown", type=int, default=5, help="Initial seconds to position phone before shot 1.")
    p.add_argument("--photo-timeout", type=float, default=10.0, help="Max seconds to wait for each JPEG.")
    p.add_argument("--display-px", type=int, default=None, help="Override displayed symbol square size in px.")
    p.add_argument("--camera-dir", type=str, default=CAMERA_DIR, help="Phone directory where Camera writes JPEGs.")
    p.add_argument("--no-launch-camera", action="store_true", help="Do not send STILL_IMAGE_CAMERA intent.")
    p.add_argument("--delete-pulled", action="store_true", help="Delete pulled benchmark photos from the phone after pulling.")
    p.add_argument("--test-shutter", action="store_true", help="Test taking and pulling a single photo, then exit.")
    p.add_argument("--output-prefix", type=str, default="smartphone", help="Prefix for files in benchmarks/results/.")
    args = p.parse_args()
    if args.tap_xy:
        x_s, y_s = args.tap_xy.split(",")
        args.tap_xy = (int(x_s), int(y_s))
    return args


def main() -> None:
    args = parse_args()
    device = get_device_info()
    print(f"Connected phone: {device['manufacturer']} {device['model']} (Android {device['android_version']}, serial {device['serial']})")

    if args.test_shutter:
        print(f"Testing shutter mode '{args.shutter}' against {args.camera_dir}...")
        if not args.no_launch_camera:
            launch_camera_app(device["serial"])
            time.sleep(2.0)
        before = list_camera_files(device["serial"], args.camera_dir)
        t0 = time.perf_counter()
        trigger_shutter(device["serial"], args.shutter, args.tap_xy)
        remote = wait_for_new_photo(device["serial"], before, args.camera_dir, timeout_s=args.photo_timeout)
        if not remote:
            print("FAILED: no new photo appeared. Try --shutter camera, --shutter volume_down, or --shutter tap --tap-xy X,Y", file=sys.stderr)
            sys.exit(1)
        tmp = DEFAULT_CAPTURES_DIR / "shutter_test.jpg"
        pull_photo(device["serial"], remote, tmp, delete_remote=args.delete_pulled)
        exif = extract_exif_summary(tmp)
        print(f"OK! Captured & pulled {remote} -> {tmp} in {(time.perf_counter()-t0)*1000:.0f} ms | EXIF={exif}")
        return

    run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = DEFAULT_CAPTURES_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"Preparing suite='{args.suite}' repeats={args.repeats} (captures -> {run_dir})...")
    cases = build_suite(args.suite, args.repeats)
    print(f"Ready: {len(cases)} total captures. Hold phone steadily in front of laptop screen.")

    app = SmartphoneBenchApp(args, device, cases, run_dir)
    rows = app.run()

    if not rows:
        print("No captures recorded.")
        return
    csv_p, json_p, md_p = write_outputs(run_dir, device, args, rows, args.output_prefix)
    ok = sum(1 for r in rows if r["success"])
    print(f"\nSaved {len(rows)} smartphone trials ({ok}/{len(rows)} passed):")
    print(f"  CSV   : {csv_p.relative_to(ROOT)}")
    print(f"  JSON  : {json_p.relative_to(ROOT)}")
    print(f"  Report: {md_p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
