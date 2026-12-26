# Colour Multi-State Research (Experiment C)

> **Evidence tiers**: Palette distances are **`Theoretical`**; clean round-trips are **`Digitally tested`**; software sweeps are **`Simulated`**; 5-device LCD captures are **`Smartphone tested` (`screen`)**. **No `Physically tested` (printed paper) tests were performed.**

## 1. Palette Families & CIELAB Separation [`Theoretical`]

Two hardcoded sRGB palette families were evaluated ([`color_palettes.json`](../benchmarks/results/raw/simulation/color_palettes.json)):
- **`print`** (default): conservative hues designed to stay away from extreme gamut clipping boundaries.
- **`maxsep`**: saturated sRGB primaries/secondaries maximizing theoretical CIELAB `ΔE` distance.

| `N` | `print` min `ΔE` (CIELAB) | `maxsep` min `ΔE` (CIELAB) |
|---:|---:|---:|
| 2 | 100.00 | 100.00 |
| 3 | 100.00 | 100.00 |
| 4 | 87.04 | 100.00 |
| 5 | 77.32 | 100.00 |
| 6 | 70.26 | 87.65 |
| 7 | 60.01 | 77.13 |
| 8 | 47.91 | 74.27 |

## 2. Simulated Degradation Results [`Simulated`]

Test setup: 2,048 B incompressible payload, `ECC 15%`, `scale=6`, sweeping JPEG 4:2:0 (`q=90..35`), colour cast (`0.3..0.9`), desaturation (`0.25..0.75`), Gaussian blur, and composite camera presets ([`color.csv`](../benchmarks/results/raw/simulation/color.csv), [`color_palettes_degradation.png`](../benchmarks/graphs/color_palettes_degradation.png)).

| Family | `N` | Classifier | Passed / Total | Failed conditions |
|---|---:|---|---:|---|
| `print` | 4, 6 | `lab` / `rgb` | 17/17 · 11/11 | None |
| `print` | 8 | `lab` | 16/17 | `camera_severe` (`v0.9.0`) |
| `print` | 8 | `rgb` | 11/11 | None (blur/camera presets evaluated under `lab`) |
| `maxsep` | 4, 6, 8 | `lab` / `rgb` | 17/17 · 11/11 | None |

In multi-seed `v0.9.0` benchmarks (`n=20`/cell, [`MULTISEED_REPORT.md`](../benchmarks/results/raw/simulation/MULTISEED_REPORT.md)), `color_n6_print_e15_8k` hit **`20/20`** on all 7 conditions, `color_n8_maxsep_e25_8k` hit **`19/20`** on `camera_severe`, and `color_n8_print_e25_8k` hit **`14/20`** (`18/20` for both under `v0.9.2` in the JAB Code comparison benchmark).

## 3. Real Smartphone Cross-Brand Findings [`Smartphone tested`, `screen`]

Across **5 Android devices (3 brands, Android 11–17, `v0.9.2` blind decoder)** ([`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md)):

| Config (8,192 B raw) | Xiaomi `2404` | Xiaomi `23053` | realme `RMX3990` | Samsung `SM-A105F` | Samsung `SM-A556E` | Pooled LAB [95% CI] |
|---|---:|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | 3/8 | 5/5 | 0/3 | 0/4 | 2/7 | `10/27 (37.0%)` `[21.5, 55.8]` |
| `color_n7_print_e20_8k` | 2/5 | 5/5 | 2/2 | 0/4 | 0/7 | `9/23 (39.1%)` `[22.2, 59.2]` |
| **`color_n8_print_e25_8k`** | **8/8** | **5/5** | 2/3 | **4/4** | **6/7** | **`25/27 (92.6%)` `[76.6, 97.9]`** |
| **`color_n8_print_e27_8k`** | **5/5** | **5/5** | **2/2** | 3/4 | **6/7** | **`21/23 (91.3%)` `[73.2, 97.6]`** |
| `color_n8_maxsep_e25_8k` | 7/7 | 5/5 | 3/3 | 0/4 | 0/7 | `15/26 (57.7%)` `[39.0, 74.5]` |
| `color_n8_maxsep_e27_8k` | 5/5 | 5/5 | 3/3 | 0/4 | 1/7 | `14/24 (58.3%)` `[38.8, 75.5]` |

Key conclusions:
- **Samsung ISP primary clipping (`maxsep` vs. `print`)**: Despite higher theoretical `ΔE` (`74.27` vs. `47.91`), `maxsep` collapsed from **`23/23 (100%)`** on Xiaomi + realme to **`1/22 (4.5%)`** on Samsung ISPs (Galaxy A10 and A55), where aggressive tone mapping compresses saturated blues, cyans, and greens. **`print`** stayed reliable across all three brands (**`46/50 = 92.0%`** combined at 25–27% ECC).
- **CIELAB over RGB for portability**: While normalized RGB produced slightly lower SER on Xiaomi sensors, on Samsung `SM-A105F` `print N=8` recovered **`7/8`** in CIELAB (`SER = 0.019–0.028`) vs. **`0/8`** in RGB (`SER = 0.196–0.200`). CIELAB is the recommended default.
- **Unresolved printed-paper risk**: Quadratic black/white normalization cannot invert CMYK gamut clipping, metamerism, spectral crosstalk, or mixed-illuminant white balance on ink/paper.
