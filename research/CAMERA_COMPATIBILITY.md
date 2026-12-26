# Camera Compatibility Analysis

> **Evidence tiers**: Software simulations are strictly **`Simulated`**. Real **`Smartphone tested` (`capture_medium=screen`)** captures span **5 Android devices across 3 brands (Android 11–17, 217 real photos)**. **No `Physically tested` (printed paper), iOS, or real-smartphone JAB Code results exist.**

## 1. Simulated Camera Pipeline Model [`Simulated`]

Composite presets in [`src/xqr/simulation/degrade.py`](../src/xqr/simulation/degrade.py) apply transformations in capture order:

| Preset | Perspective | Illum. gradient | Colour cast | Desaturation | Blur `σ` (px) | Noise `σ` | JPEG 4:2:0 Q |
|---|---:|---:|---:|---:|---:|---:|---:|
| `clean` | 0 | 0 | 0 | 0 | 0 | 0 | lossless |
| `mild` | 0.20 | 0.15 | 0.25 | 0.10 | 0.45 | 3.0 | 85 |
| `moderate` | 0.35 | 0.28 | 0.45 | 0.20 | 0.75 | 6.0 | 72 |
| `severe` | 0.50 | 0.40 | 0.65 | 0.35 | 1.10 | 10.0 | 55 |

Additional single-axis transforms used in multi-seed and JAB Code benchmarks: RGGB Bayer CFA demosaicing (`apply_bayer_demosaic`), approximate CMYK gamut attenuation (`apply_cmyk_gamut`), and directional motion blur (`apply_motion_blur`, lengths 3 and 5 px).

**Not modelled by software simulation:** radial lens barrel/pincushion distortion, field curvature, chromatic aberration, vendor ISP tone curves/sharpening halos, auto-exposure/HDR, display PWM flicker, real ink dot gain/paper texture, and rolling shutter skew.

## 2. Standard Baselines [`Digitally tested` / `Simulated`]

### 2.1 Traditional QR Version 40 (`segno` + `zbarimg 0.23.93`)

At `scale=6` (`1,110 × 1,110` px, [`qr_baseline.csv`](../benchmarks/results/raw/simulation/qr_baseline.csv)), all four EC levels (L/M/Q/H) passed `clean`, `jpeg_q75`, `blur_0.7`, `noise_8`, and `camera_severe` (seed 88), but failed `camera_mild` (seed 66) and `camera_moderate` (seed 77) — `16/24 (66.7%)` simulated — pointing to perspective-jitter sensitivity in `zbarimg`'s finder locator rather than EC exhaustion.

### 2.2 JAB Code 2.0.0 (`ISO/IEC 23634`, Fraunhofer SIT Reference)

Tested across **987 `Simulated` trials** (`scale=6`, `n=20` seeds/condition, [`jabcode_vs_xqr_summary.json`](../benchmarks/results/raw/simulation/jabcode_vs_xqr_summary.json)):

- **1-symbol (`145 × 145`, 4,000 B)**: `20/20` on `camera_mild` and `bayer_jpeg_q75`, `19/20` on `cmyk_cam_mild`, `11–13/20` on `camera_moderate`, and **`0/20`** on `camera_severe`.
- **2-symbol docked (`290 × 145`, 8,192 B)**: `4–6/20 (20–30%)` on `camera_mild`, `1–2/20` on `camera_moderate`, **`0/20`** on `camera_severe` — docked secondary symbols lack outer corner finders.
- **XQR `v0.9.2` `N=8` (8,192 B)**: **`20/20`** across six conditions and **`18/20 (90%)`** on `camera_severe`.

## 3. Resolution & Print Sizing [`Theoretical`]

A `177 × 177` grid plus 4-module quiet zone spans **185 modules** per side:

| Modality | Est. min px/module | Symbol width (px) | Width @ 0.4 mm/mod | Width @ 0.6 mm/mod |
|---|---:|---:|---:|---:|
| Binary (`N=2`) | 2–3 px | ~370–555 px | ~7.4 cm | ~11.1 cm |
| Grayscale / Colour (`N=4..8`) | 4–6 px (simulated) | ~740–1,110 px | ~7.4 cm | ~11.1 cm |
| Shape / Hybrid (`N=3..8`) | 10–12 px (digital) | ~1,850–2,220 px | ~7.4 cm | ~11.1 cm |

A 12 MP phone (`4000 × 3000` px) filling 60% of the short axis yields `~9.7 px/module`, sufficient for binary/colour but tight for shapes/hybrid once defocus, Bayer CFA, and hand tremor enter.

## 4. Real Smartphone Screen-Capture Findings [`Smartphone tested`, `screen`]

Full dataset: [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md) · [`ablation_5devices_summary.json`](../benchmarks/results/raw/smartphone/ablation_5devices_summary.json).

- **Cohort (217 photos, 199 XQR + 18 QR V40-L)**: Xiaomi `2404ARN45A` (A15), Xiaomi `23053RN02A` (A15), realme `RMX3990` (A16), Samsung `SM-A105F` (A11), Samsung `SM-A556E` (A17).
- **Finder detection**: **`198/199 (99.5%)`** XQR (single miss on `RMX3990`) vs. **`5/18 (27.8%)`** QR V40-L (`zbarimg`).
- **Unmodelled optics encountered in reality**: ~0.3–0.7 module radial barrel distortion, LCD/Bayer neighbour bleed, and 12–18 `ΔE` calibration-strip drift.
- **5-device blind decoder ablation (`v0.9.0 → v0.9.1 → v0.9.2`, CIELAB)**:
  - All 199 XQR photos: **`18/199 (9.0%) → 61/199 (30.7%) → 110/199 (55.3%)`**.
  - Target 8 KiB (`color_n8_print`, 25–27% ECC): **`14/50 (28.0%) → 23/50 (46.0%) → 46/50 (92.0%)`** (unseen Samsung devices: **`0/22 → 0/22 → 19/22 = 86.4%`**).
- **Color-space portability**: on Samsung `SM-A105F`, `print N=8` recovered `7/8` in CIELAB (`SER = 0.019–0.028`) vs. **`0/8`** in normalized RGB (`SER = 0.196–0.200`), making CIELAB the safer cross-brand default despite RGB edging ahead on Xiaomi sensors.

## 5. Protocol Needed for Printed-Paper Validation (Future Work)

1. Print XQR `color N=6/8` (`print` and `maxsep`), `grayscale N=4/6`, and QR V40 side-by-side at 5, 7.5, and 10 cm on matte paper (laser + inkjet).
2. Capture with ≥ 3 smartphones (including iOS) across daylight, warm indoor LED, fluorescent, oblique angles (0°/15°/30°), and handheld distances.
3. Evaluate decode rate, SER, calibration drift, and header recovery; publish strictly as `Physically tested`.
