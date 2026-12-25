# Colour Multi-State Research (Experiment C)

> Labels: Palette distances are **`Theoretical`**; clean round-trips are **`Digitally tested`**; JPEG/cast/desaturation/blur/camera sweeps are **`Simulated`**. No physical printer or smartphone tests were performed.

## 1. Palette Families & CIELAB Separation [`Theoretical`]

Two hardcoded sRGB palette families were evaluated ([color_palettes.json](../benchmarks/results/raw/simulation/color_palettes.json)):
- **`print`** (default): conservative hues chosen to stay closer to ink/toner gamuts.
- **`maxsep`**: extreme saturated sRGB primaries/secondaries maximizing digital CIELAB `ΔE` distance.

| `N` | `print` min `ΔE` (CIELAB) | `maxsep` min `ΔE` (CIELAB) |
|---:|---:|---:|
| 2 | 100.00 | 100.00 |
| 3 | 100.00 | 100.00 |
| 4 | 87.04 | 100.00 |
| 5 | 77.32 | 100.00 |
| 6 | 70.26 | 87.65 |
| 7 | 60.01 | 77.13 |
| 8 | 47.91 | 74.27 |

Note: At `N=8`, `maxsep` retains `min ΔE = 74.27` vs. `47.91` for `print` — a substantial digital margin advantage, **at the cost of using extreme sRGB colours like pure `(0, 255, 0)` that cannot be faithfully reproduced in CMYK ink**.

## 2. Simulated Degradation Results (`print` vs `maxsep`, `lab` vs `rgb`) [`Simulated`]

Test setup: 2,048 B incompressible payload, `ECC 15%`, `scale=6`, sweeps over JPEG 4:2:0 (`q=90, 75, 55, 35`), white-balance colour cast (`0.3, 0.6, 0.9`), desaturation (`0.25, 0.50, 0.75`), plus Gaussian blur and composite camera presets for `lab` ([color.csv](../benchmarks/results/raw/simulation/color.csv), [color_palettes_degradation.png](../benchmarks/graphs/color_palettes_degradation.png)).

| Family | `N` | Classifier | Passed / Total | Failed conditions |
|---|---:|---|---:|---|
| `print` | 4 | `lab` / `rgb` | 17/17 · 11/11 | None |
| `print` | 6 | `lab` / `rgb` | 17/17 · 11/11 | None |
| `print` | 8 | `lab` | 16/17 | `camera_severe` |
| `print` | 8 | `rgb` | 11/11 | None (note: blur/camera presets tested under `lab`) |
| `maxsep` | 4 | `lab` / `rgb` | 17/17 · 11/11 | None |
| `maxsep` | 6 | `lab` / `rgb` | 17/17 · 11/11 | None |
| `maxsep` | 8 | `lab` / `rgb` | 17/17 · 11/11 | None |

## 3. 8 KiB Incompressible Colour Stress Test [`Digitally tested` / `Simulated`]

From [stress_8kb.csv](../benchmarks/results/raw/simulation/stress_8kb.csv) (default `print` palette, 8,192 B random payload, `compression="none"`, `scale=6`):

- **`color N=6 @ 15% ECC`** (`99.13%` full): **6 / 6** passed (including `camera_severe`).
- **`color N=8 @ 15% ECC`** (`85.39%` full): **5 / 6** passed; failed `camera_severe` (`SER = 0.0148`, 1 RS block failed).
- **`color N=8 @ 25% ECC`** (`96.77%` full): **6 / 6** passed (including `camera_severe`).

This is the single strongest configuration tested in simulation for incompressible 8 KiB data: **colour `N=8` with `25%` ECC**.

## 4. Real-World Findings & Caveats

### 4.1 Real Smartphone Screen Captures [`Smartphone tested`, `capture_medium = screen`]
Across **60 raw 8,192 B captures** on Xiaomi `2404ARN45A` and Xiaomi `23053RN02A` (`v0.9.1`, [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md)):
- **Normalized RGB beat CIELAB on real screen captures**: On Phone #2, RGB lowered mean SER by **2.5×–4×** on every single config (`print`: `0.00073–0.00165` vs `0.00213–0.00407` in LAB). On Phone #1, RGB also lowered mean SER on all 6 configs (`0.0172–0.0273` vs `0.0246–0.0274`).
- **`print` had lower SER than `maxsep`** on both phones (e.g., pooled `N=8 @ 27%` RGB: `0.01045` vs `0.01507`), even though `maxsep` had higher theoretical CIELAB `ΔE` (`74.27` vs `47.91`). On the Xiaomi sensors, `maxsep`'s pure blue `(0,0,255)` and cyan `(0,128,255)` sat closer after camera colour matrices and white balance.
- **ECC margin matters more than peak `N=6` simulation pass rate**: `N=6 @ 15%` passed `5/5` on Phone #2 (`SER 0.0008` RGB) but `0/5` on Phone #1 (`SER 0.0172` RGB), whereas `N=8 @ 27%` achieved **`10/10` (`100%`)** in RGB for both palettes.

### 4.2 Unvalidated Printed-Paper Caveats (`Physically tested` = None)
- Surface normalization from black/white modules removes multiplicative tint and linear offset, but **cannot** invert cross-channel spectral crosstalk, metamerism, CMYK ink gamut compression, or mixed-illuminant white balance (e.g. warm tungsten + cool window light).
- JPEG 4:2:0 subsampling (`2×2` chroma blocks) had limited impact at `scale=6` in simulation and `~10–15` px/module on full-frame phone screen captures. At farther capture distances where modules shrink to `2–3` px, chroma bleeding between adjacent colours will be dramatically worse.
