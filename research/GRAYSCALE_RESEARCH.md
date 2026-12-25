# Grayscale Multi-State Research (Experiment B)

> Labels: Clean round-trips are **`Digitally tested`**; blur/noise/JPEG/illumination/camera sweeps are **`Simulated`**. No physical or smartphone tests were conducted.

## 1. Encoding & Calibration Method

- Levels: linearly spaced sRGB values `round(i * 255 / (N - 1))` for `N ≥ 2` (`N=2` is pure black/white).
- Surface normalization: quadratic RGB white/black illumination surfaces fit via 4-iteration MAD sigma clipping using all known function modules (finders, separators, timing, alignment), all 4 decoded header rows, and quiet-zone white samples.
- Normalized reflectance `g = (rgb - black) / max(white - black, 8.0)` averaged across channels into 1-D luminance.
- Per-state median centroids estimated from the 8 calibration modules per state (rows 13–14, 4 repeats).

## 2. Simulated Degradation Results [`Digitally tested` / `Simulated`]

Test setup: 2,048 B incompressible random payload (clamped to capacity if smaller), `ECC 15%`, `scale=6` (1,110×1,110 px symbol), 19 conditions per `N` ([grayscale.csv](../benchmarks/results/raw/simulation/grayscale.csv), [grayscale_degradation.png](../benchmarks/graphs/grayscale_degradation.png)).

| `N` | Passed / Total | Failed conditions | Notes |
|---:|---:|---|---|
| 2 | 19 / 19 | None | Full margin; equivalent to binary with sparse alignment |
| 3 | 19 / 19 | None | Robust across entire simulated sweep |
| 4 | 19 / 19 | None | Best practical grayscale balance in simulation |
| 5 | 18 / 19 | `gaussian_blur(1.4)` | Adjacent-level smearing at edges |
| 6 | 18 / 19 | `gaussian_blur(1.4)` | Minimum `N` for raw 8 KiB @15% ECC |
| 8 | 17 / 19 | `gaussian_blur(1.4)`, `camera_severe` | Margin narrows sharply (36.4 sRGB step) |
| 16 | 15 / 19 | `gaussian_blur(1.0, 1.4)`, `camera_moderate`, `camera_severe` | Step size only 17 sRGB levels — impractical beyond digital |

## 3. 8 KiB Incompressible Grayscale Stress Test [`Digitally tested` / `Simulated`]

From [stress_8kb.csv](../benchmarks/results/raw/simulation/stress_8kb.csv) (actual 8,192 B random payload, `compression="none"`, `scale=6`):

- **`N=6 @ 15% ECC`** (`8,264 B` capacity, `99.13%` full): **6 / 6** passed (`clean`, `jpeg_420 q=75`, `gaussian_noise σ=8`, `camera_mild`, `camera_moderate`, `camera_severe`).
- **`N=8 @ 15% ECC`** (`9,594 B` capacity, `85.39%` full): **5 / 6** passed; failed `camera_severe` (`SER = 0.0588`, 42 RS blocks failed).

## 4. Limitations (Why Physical Printing Will Be Harder)

- sRGB linearity is **not** preserved by paper/ink reflectance (dot gain, matte vs. glossy glare, toner density drift).
- Real cameras apply automatic exposure, local tone mapping (HDR), and lens vignetting that may deviate from a global quadratic surface.
- Therefore `N=6..8` passing in `Simulated` tests does **not** establish that 6–8 grayscale levels can be scanned reliably off paper with a smartphone.
