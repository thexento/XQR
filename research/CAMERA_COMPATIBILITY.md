# Camera Compatibility Analysis

> **UPDATE (2026-12-20) — HONESTY DISCLOSURE**
> Software simulations below are strictly **`Simulated`**. In addition, real **`Smartphone tested` (`capture_medium = screen`)** captures have now been collected via USB+ADB (`scripts/run_smartphone_bench.py`) on two Xiaomi Android 15 devices photographing a laptop LCD screen. **NO `Physically tested` (printed paper) results exist yet.** See [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md) and Section 5 below.

## 1. Simulated Camera Pipeline Model [`Simulated`]

Our composite presets apply operations in capture order:

| Preset | Perspective | Illum. gradient | Colour cast | Desaturation | Blur `σ` (px) | Noise `σ` | JPEG 4:2:0 Q |
|---|---:|---:|---:|---:|---:|---:|---:|
| `clean` | 0 | 0 | 0 | 0 | 0 | 0 | lossless |
| `mild` | 0.20 | 0.15 | 0.25 | 0.10 | 0.45 | 3.0 | 85 |
| `moderate` | 0.35 | 0.28 | 0.45 | 0.20 | 0.75 | 6.0 | 72 |
| `severe` | 0.50 | 0.40 | 0.65 | 0.35 | 1.10 | 10.0 | 55 |

### What this simulator does NOT model
Real smartphone optical and ISP pipelines introduce phenomena absent from our synthetic tests:
- Lens distortion (barrel/pincushion), field curvature, chromatic aberration.
- Bayer CFA demosaicing & sharpening halos (affects sharp colour edges and tiny glyphs).
- Auto-exposure, local HDR tone mapping, flash glare, mixed-illuminant white balance.
- Printer CMYK gamut clipping, ink bleed / dot gain, toner banding, paper texture/curl.
- Motion blur from hand tremor, rolling shutter skew, autofocus hunting.

## 2. Traditional QR Version 40 Baseline (`zbarimg`) [`Digitally tested` / `Simulated`]

Using `segno` (`boost_error=False`) at `scale=6` (1,110×1,110 px) decoded by `zbarimg 0.23.93` ([qr_baseline.csv](../benchmarks/results/raw/simulation/qr_baseline.csv)):

| Condition | Label | V40-L (2,953 B) | V40-M (2,331 B) | V40-Q (1,663 B) | V40-H (1,273 B) |
|---|---|---:|---:|---:|---:|
| `clean` | `Digitally tested` | PASS | PASS | PASS | PASS |
| `jpeg_q75` | `Simulated` | PASS | PASS | PASS | PASS |
| `blur_0.7` | `Simulated` | PASS | PASS | PASS | PASS |
| `noise_8` | `Simulated` | PASS | PASS | PASS | PASS |
| `camera_mild` (seed 66) | `Simulated` | FAIL | FAIL | FAIL | FAIL |
| `camera_moderate` (seed 77) | `Simulated` | FAIL | FAIL | FAIL | FAIL |
| `camera_severe` (seed 88) | `Simulated` | PASS | PASS | PASS | PASS |

Note: `zbarimg` failed `camera_mild` and `camera_moderate` across all 4 EC levels while passing `camera_severe` — consistent with perspective-warp geometry sensitivity in `zbarimg`'s finder locator for specific corner jitters rather than EC capacity exhaustion (note XQR's 6-point alignment-pattern homography refinement recovered all three seeds on `color N=8 @25%` and `grayscale N=6 @15%`).

## 3. Resolution & Physical Print Requirements [`Theoretical`]

A 177 × 177 symbol plus 4-module quiet zone spans **185 modules** per side:

| Modality | Est. minimum px/module | Symbol pixels across | Typical print width @ 0.4 mm/module | Typical print width @ 0.6 mm/module |
|---|---:|---:|---:|---:|
| Binary (`N=2`) | 2–3 px (Nyquist) | ~370–555 px | ~7.4 cm | ~11.1 cm |
| Grayscale / Colour (`N=4..8`) | 4–6 px (simulated) | ~740–1,110 px | ~7.4 cm | ~11.1 cm |
| Shape / Hybrid (`N=3..8`) | 10–12 px (measured digital) | ~1,850–2,220 px | ~7.4 cm | ~11.1 cm |

A 12 MP smartphone camera (4000 × 3000 px) framing a symbol to fill 60% of the short axis captures `~1,800 px` across the symbol — giving **~9.7 px/module** under ideal framing, which is comfortable for binary/grayscale/colour in theory, but marginal for shapes/hybrid once defocus, Bayer demosaicing, and motion blur are included.

## 4. Protocol Needed for Printed-Paper Validation (Future Work)

Before claiming printed-paper compatibility, test on physical media:
1. Print XQR `color N=6/8` (`print` and `maxsep`), `grayscale N=4/6`, and `QR V40` side-by-side at 5 cm, 7.5 cm, and 10 cm on matte paper (laser + inkjet).
2. Capture with ≥ 3 real smartphones (iOS/Android, budget + flagship) across daylight, warm indoor LED, fluorescent, oblique angles (0°/15°/30°), and handheld distances.
3. Measure decode rate, symbol error rate, calibration drift, and header recovery, then label those results `Physically tested`.

## 5. Real Smartphone Screen-Capture Findings [`Smartphone tested`, `capture_medium = screen`]

Full data: [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md), [`smartphone_two_device_8k.png`](../benchmarks/graphs/smartphone_two_device_8k.png).

- **Devices**: Xiaomi `2404ARN45A` (`4000×3000`, ISO `204–310`, `1/50 s`) and Xiaomi `23053RN02A` (`4080×3072`, ISO `125–198`, `1/50 s`), both Android 15 (SDK 35).
- **Discovery of unmodelled real-world distortions (`v0.9.0 → v0.9.1`)**:
  - Real phone photos revealed ~0.3-module **barrel distortion**, **LCD/Bayer neighbour bleed** (causing 10–20× higher errors in the centre than near finders), and **12–18 ΔE calibration-strip drift** relative to data modules.
  - Implementing a blind **9-point quadratic residual warp + tight 3×3 centre sampling + 3-iteration core-margin colour EM** (`v0.9.1`) raised Phone #1 `N=8` raw 8 KiB recovery from `2/20 (10%)` to `18/20 (90%)` in both LAB and RGB (`print e25/e27` and `maxsep e27` all `5/5` in RGB).
- **Pooled raw 8,192 B results (`v0.9.1`, `n = 10`/config across 2 phones)**:
  - `color_n8_maxsep_e27_8k`: **10/10 (100%)** LAB & RGB (SER `0.0184` / `0.0151`)
  - `color_n8_print_e27_8k`: **10/10 (100%)** RGB, `9/10` LAB (SER `0.0105` / `0.0143`)
  - `color_n8_print_e25_8k`: **10/10 (100%)** RGB, `9/10` LAB (SER `0.0110` / `0.0152`)
  - `color_n8_maxsep_e25_8k`: **10/10 (100%)** LAB, `8/10` RGB
  - `color_n6_print_e15_8k` / `color_n7_print_e20_8k`: `5/10` (`5/5` on Phone #2, `0/5` on Phone #1)
- **QR V40-L baseline (Phone #1 quick run)**: `zbarimg` recovered `1/3 (33.3%)` while XQR `binary N=2 @ 15%` (`3,203 B`) recovered `3/3 (100%)` and `color N=8 @ 25%` (`8,192 B`, `v0.9.1`) recovered `3/3 (100%)`.
- **Total XQR finder + header detection rate**: `77/77 (100.0%)` across all real captures.
