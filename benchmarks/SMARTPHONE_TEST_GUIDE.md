# Automated USB + ADB Smartphone Test Guide

This harness lets you collect real **`Smartphone tested`** measurements (`capture_medium = "screen"`) without tapping the shutter dozens of times.

## How it works
1. Connect your Android phone with USB debugging enabled (`adb devices`).
2. [`scripts/run_smartphone_bench.py`](../scripts/run_smartphone_bench.py) launches the phone's stock Camera app.
3. The laptop displays each XQR symbol (or QR V40 baseline) crisply on a pure white `tkinter` window using nearest-neighbor scaling.
4. After `--settle` seconds (for refresh + autofocus), the laptop triggers the phone shutter via `adb`, pulls the newly saved JPEG over USB, decodes it (`decode_image()` or `zbarimg`), records **capture time, decode time, SER, RS stats, and real camera EXIF**, and automatically advances to the next symbol.
5. Pulled JPEGs go to `benchmarks/datasets/generated/smartphone_captures/` (gitignored). Aggregated tables & Wilson 95% CIs are saved to `benchmarks/results/smartphone_*.{csv,json,md}`.

## Step 1 — Verify the shutter trigger (2 seconds)
On most Android / Xiaomi phones, `volume_up` (`KEYCODE_VOLUME_UP`) takes a photo immediately when Camera is open:

```bash
.venv/bin/python scripts/run_smartphone_bench.py --test-shutter --shutter volume_up
```

If your phone does not respond, try `--shutter camera`, `--shutter volume_down`, or `--shutter tap --tap-xy X,Y` (the shutter button coordinates on your phone screen).

## Step 2 — Run a real benchmark
- **Quick run** (7 configs × 3 repeats = 21 shots, ~1.5 min):
  ```bash
  .venv/bin/python scripts/run_smartphone_bench.py --suite quick --repeats 3 --shutter volume_up
  ```
- **8 KiB focus run** (5 raw 8,192 B configs × 5 repeats = 25 shots):
  ```bash
  .venv/bin/python scripts/run_smartphone_bench.py --suite 8k --repeats 5 --shutter volume_up
  ```
- **Full suite** (14 configs including `shape` & `hybrid` × 3 repeats = 42 shots):
  ```bash
  .venv/bin/python scripts/run_smartphone_bench.py --suite full --repeats 3 --shutter volume_up
  ```

Optional useful flags:
- `--settle 1.8` — extra autofocus settle time per shot.
- `--delete-pulled` — delete each pulled benchmark JPEG from `/sdcard/DCIM/Camera/` after pulling (off by default for safety).
- Controls in the laptop window: **`Space`** pause/resume, **`Enter`** capture immediately, **`Esc` / `q`** stop early and save collected results.

## Scientific honesty note
Results from this script are genuinely **`Smartphone tested`** (real lens, Bayer sensor, autofocus, ISP, JPEG encoder), with `capture_medium = "screen"` recorded explicitly so they are never conflated with printed-paper tests.
