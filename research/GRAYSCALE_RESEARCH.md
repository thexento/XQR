# Grayscale Multi-State Research (Experiment B)

> **Evidence tiers**: Clean round-trips are **`Digitally tested`**; blur/noise/JPEG/illumination sweeps are **`Simulated`**; LCD captures are **`Smartphone tested` (`screen`)**. **No `Physically tested` (printed paper) tests were performed.**

## 1. Encoding & Calibration Method

- Levels: linearly spaced sRGB values `round(i * 255 / (N - 1))` for `N ≥ 2` (`N=2` is pure black/white).
- Surface normalization: quadratic RGB white/black illumination surfaces fit via 4-iteration MAD sigma clipping from known function modules (finders, separators, timing, alignment), all 4 decoded header rows, and quiet-zone white samples.
- Normalized reflectance `g = (rgb - black) / max(white - black, 8.0)` averaged into 1-D luminance; per-state median centroids estimated from the 8 calibration modules per state (rows 13–14, 4 repeats).

## 2. Simulated Degradation Results [`Digitally tested` / `Simulated`]

Test setup: 2,048 B incompressible random payload (clamped to capacity if smaller), `ECC 15%`, `scale=6` (`1,110 × 1,110` px), 19 conditions per `N` ([`grayscale.csv`](../benchmarks/results/raw/simulation/grayscale.csv), [`grayscale_degradation.png`](../benchmarks/graphs/grayscale_degradation.png)).

| `N` | Passed / Total | Failed conditions | Notes |
|---:|---:|---|---|
| 2 | 19 / 19 | None | Full margin; binary with sparse alignment |
| 3 | 19 / 19 | None | Robust across entire simulated sweep |
| 4 | 19 / 19 | None | Best simulated grayscale balance |
| 5 | 18 / 19 | `gaussian_blur(1.4)` | Adjacent-level smearing at edges |
| 6 | 18 / 19 | `gaussian_blur(1.4)` | Minimum `N` for raw 8 KiB @ 15% ECC |
| 8 | 17 / 19 | `gaussian_blur(1.4)`, `camera_severe` | Margin narrows sharply (36.4 sRGB step) |
| 16 | 15 / 19 | `gaussian_blur(1.0, 1.4)`, `camera_moderate`, `camera_severe` | Step size only 17 sRGB levels |

In the multi-seed `v0.9.0` suite (`n=20`/cell, [`MULTISEED_REPORT.md`](../benchmarks/results/raw/simulation/MULTISEED_REPORT.md)), `gray_n4_e15_6k` (6,000 B ref) hit **`20/20`** everywhere while `gray_n6_e15_8k` dropped to **`11/20 (55.0%)`** on `camera_severe`.

## 3. Real Smartphone Screen Results [`Smartphone tested`, `screen`]

Across 5 Android smartphones (`v0.9.2`, [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md)):

- **`gray_n4_e15`** (`6,402 B`): **`2/16 (12.5%)`**, mean `SER = 0.0865`.
- **`gray_n6_e15_8k`** (`8,192 B`): **`0/16 (0.0%)`**, mean `SER = 0.2037`.

**Measured cause — display gamma S-curve:** Calibration-strip readouts from real Xiaomi `gray_n6` captures mapped ideal linear levels:

```text
Ideal linear:  [0.00,  0.20,  0.40,  0.60,  0.80,  1.00]
Measured LCD:  [-0.03, 0.07,  0.33,  0.66,  0.88,  1.02]
```

The S-curve compresses dark levels together while optical scatter from bright neighbours lifts black modules, collapsing adjacent state margins below RS recovery range.

## 4. Verdict & Printed-Paper Outlook

Multi-level grayscale (`N ≥ 4`) is **not viable** with linear sRGB spacing on uncalibrated smartphone screen-to-camera pipelines. Future work testing gamma-precompensated ramps (and real paper/ink reflectance curves) would be required before revisiting grayscale above `N=2`.
