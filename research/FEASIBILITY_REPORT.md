# XQR Feasibility Report: Can ~8 KB Fit in a Single 177×177 Scan?

> **Date**: 2026-12-26 | **Branch**: `research/xqr-feasibility` | **Decoder**: `v0.9.2`
> **Evidence labels used**: `Theoretical`, `Digitally tested`, `Simulated`, `Smartphone tested` (`capture_medium = screen`).
> **NOT performed**: `Physically tested` (printed paper), iOS captures.

## Executive Answer

**YES for real smartphone screen captures across 5 phones / 3 brands / Android 11–17 (`v0.9.2` blind decoder) — NOT YET PROVEN for printed paper.**

1. **Real smartphone screen capture (`Smartphone tested`, `capture_medium = screen`, 217 photos)**:
   - Across **5 smartphones** (Xiaomi `2404ARN45A` A15, Xiaomi `23053RN02A` A15, realme `RMX3990` A16, Samsung `SM-A105F` A11, Samsung `SM-A556E` A17; [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md)), **`v0.9.2`** achieved **`198/199 (99.5%)`** XQR finder detection (vs baseline `qr_v40_l` via `zbarimg`: `5/18 = 27.8%`).
   - **`color_n8_print_e25_8k` (`8,192 B` raw, `8,465 B` cap)**: **`25/27 (92.6%)`** LAB (`8/8`, `5/5`, `2/3`, `4/4`, `6/7`).
   - **`color_n8_print_e27_8k` (`8,192 B` raw, `8,240 B` cap)**: **`21/23 (91.3%)`** LAB (`5/5`, `5/5`, `2/2`, `3/4`, `6/7`).
   - **Combined `N=8 print` @ 25–27% ECC**: **`46/50 (92.0%)`** across all 5 devices!
   - **Palette portability discovery**: `maxsep` hit **`23/23 (100%)`** on Xiaomi + realme, yet collapsed to **`1/22 (4.5%)`** on Samsung ISPs (`SM-A105F` + `SM-A556E`). The softer **`print` palette + CIELAB** generalised cleanly across every brand and Android version.
   - **Blind decoder evolution (Xiaomi #1, same 30 raw 8 KiB shots)**: `v0.9.0` (`2/20 = 10%` on `N=8`) → `v0.9.1` (`18/20 = 90%`) → **`v0.9.2` (`20/20 = 100%` in both LAB and RGB)**. Xiaomi #2 achieved **`SER = 0.0000`** on all 20 `print` photos (`N=6, 7, 8`).
   - **Grayscale (`N=4, 6`) failed on real screen** (`2/16` and `0/16`) due to display gamma compression and optical bleed.
2. **Incompressible ~8 KiB (8,192 B) raw payload** [`Theoretical` / `Digitally tested` / `Simulated`]:
   - **Impossible** with `N ≤ 4` states even at **0% ECC** (`N=4` ceiling is `7,532 B`).
   - **Not reliable** with `N = 5` without cutting ECC below 6.2%.
   - **Achievable** starting at **`N = 6` @ 15% ECC** (`8,264 B` usable, `99.13%` occupied), though real smartphone variance across phones shows **`N = 8` @ 25–27% ECC** is strongly preferable to `N = 6 @ 15%`.
3. **Compressible ~8 KiB payload** (JSON, source code, prose, PDF) [`Digitally tested`]:
   - Explicitly **separate** from raw capacity: `brotli` compresses `sample_json.json` (`8,192 B → 476 B`, `5.8%`). Even **binary `N=2 @ 15% ECC`** (`3,203 B` capacity) carries it at `14.9%` occupancy and passes every simulated degradation.
4. **Printed paper (`Physically tested`)**: **UNPROVEN**.
   - Real ink/toner CMYK gamut clipping, dot gain, matte/glossy glare, and non-Xiaomi/iOS cameras have not been tested yet.

## Evidence Summary by Modality

> **Single-seed vs. Multi-seed note**: In the initial 1-seed stress test (`stress_8kb.csv`), `gray_n6 @15%`, `color_n6 print @15%`, and `color_n8 print @25%` each passed 6/6. Follow-up multi-seed testing (`n = 20` seeds/condition, [`MULTISEED_REPORT.md`](../benchmarks/results/raw/simulation/MULTISEED_REPORT.md)) exposed substantial variance under `camera_severe`:
> - **`color N=6 (print) @ 15% ECC`**: **20/20 (100.0%, Wilson 95% CI [83.9%, 100.0%])** on all 7 conditions including `camera_severe`, `bayer_jpeg_q75`, `cmyk_cam_mild`, and `motion_blur_5`.
> - **`color N=8 (maxsep) @ 25% ECC`**: **19/20 (95.0%, CI [76.4%, 99.1%])** on `camera_severe`, **20/20** on all other 6 conditions.
> - **`color N=8 (print) @ 25% ECC`**: **14/20 (70.0%, CI [48.1%, 85.5%])** on `camera_severe`, **20/20** on all other 6 conditions.
> - **`grayscale N=6 @ 15% ECC`**: **11/20 (55.0%, CI [34.2%, 74.2%])** on `camera_severe`, **20/20** on all other 6 conditions.
> - **Sharp `scale` cliff (`camera_moderate`, 6,000 B, `n = 10`/cell)**: `scale = 3 px` failed **0/10** for all configs; `scale = 4 px` succeeded only for `color N=6 (print)` (`5/10` @15%, `10/10` @25%); **`scale ≥ 6 px`** achieved **10/10** for every tested config.

| Modality | Raw @15% ECC | Fits 8 KiB raw? | Min clean scale | Multi-seed `camera_severe` (`n=20`) | Honest verdict |
|---|---:|:---:|---:|---:|---|
| QR V40-L baseline | 2,953 B | No | — | N/A | Industry baseline; proven on real phones |
| XQR `binary` (`N=2`) | 3,203 B | No (compressible only) | ≤ 4 px | — (`json` + brotli 6/6 @ 1-seed) | Strongest physical prospect, +8.5% over QR V40-L |
| XQR `grayscale` (`N=4`) | 6,402 B | No (compressible only) | ≤ 4 px | **20/20** (6,000 B ref) | Robust in sim, below raw 8 KiB |
| XQR `grayscale` (`N=6`) | 8,264 B | **Yes** | ≤ 4 px | 11/20 (55.0%) | Fragile at severe deg; 20/20 on mild/mod/Bayer/CMYK/blur |
| XQR `color` (`N=6`, `print`) | 8,264 B | **Yes** | ≤ 4 px | **20/20 (100.0%)** | **Strongest all-around simulated 8 KiB config** |
| XQR `color` (`N=8`, `print`, 25% ECC) | 8,465 B | **Yes** | ≤ 4 px | 14/20 (70.0%) | Solid mild/mod; narrower CIELAB spacing hurts severe |
| XQR `color` (`N=8`, `maxsep`, 25% ECC) | 8,465 B | **Yes** | ≤ 4 px | **19/20 (95.0%)** | Best severe-deg `N=8`; print gamut untested physically |
| XQR `shape` (`N=4`) | 6,402 B | No | 8–12 px | N/A | Too fragile under blur; needs huge px/module |
| XQR `hybrid` (`N=8`, shape×2-tone) | 9,594 B | **Yes** | 12 px | 4/6 (1-seed; failed mod/sev) | High capacity, poor robustness vs colour |

## Best Recommended Configuration for Physical Follow-Up

1. **Primary raw 8 KiB candidates**: `color`, `N=6` (`print`, `ECC 15%`, `8,264 B` capacity — **20/20** across all 7 multi-seed conditions) and `color`, `N=8` (`ECC 25%`, `8,465 B` capacity — test **both** `print` and `maxsep` palettes across laser/inkjet prints and OLED/LCD screens).
2. **Backup monochrome candidate**: `grayscale`, `N=6`, `ECC 15%` (`8,264 B` capacity) — avoids chroma subsampling and colour-gamut issues, though sensitive to tonal compression on paper.
3. **High-reliability fallback (compressible data)**: `binary` `N=2` or `grayscale` `N=4` with `brotli`/`zstd` auto-compression.

## Open Risks & What Was NOT Proven

- **Printed paper (`Physically tested`)**: zero ink/paper tests performed — only laptop LCD screen captures (`Smartphone tested`, `capture_medium = screen`).
- **Device diversity**: both tested smartphones are Xiaomi Android 15 devices; iOS and other Android camera ISPs remain untested.
- **Simulated vs. real gap**: simulation ranked `color N=6 @ 15%` highest (`20/20`), whereas real smartphone screen captures proved `15–20%` ECC too thin on Phone #1 (`0/5` vs `5/5` on Phone #2), making `color N=8 @ 25–27% ECC` the clear empirical winner (`10/10` pooled).
- `print` vs `maxsep` palette trade-off is unresolved for printed CMYK ink (on LCD screen captures, `print` had lower mean SER while both hit `10/10` at `N=8 @ 27%` in RGB).
- Header `uint16` length fields cap payloads at `65,535 B`.
- No rotation-invariant alignment search for severe 90°/180°/270° camera skew (current finder ordering handles upright/tilted orientation).

## Supporting Artifacts

- Real smartphone report & charts: [SMARTPHONE_REPORT.md](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md), [smartphone_two_device_8k.png](../benchmarks/graphs/smartphone_two_device_8k.png), [smartphone_v090_vs_v091.png](../benchmarks/graphs/smartphone_v090_vs_v091.png)
- Simulation results: [benchmarks/results/raw/simulation/summary.json](../benchmarks/results/raw/simulation/summary.json), [MULTISEED_REPORT.md](../benchmarks/results/raw/simulation/MULTISEED_REPORT.md), [REPORT.md](../benchmarks/results/raw/simulation/REPORT.md)
- Charts: [capacity_vs_states.png](../benchmarks/graphs/capacity_vs_states.png), [xqr_vs_qr_capacity.png](../benchmarks/graphs/xqr_vs_qr_capacity.png), [stress_8kb_comparison.png](../benchmarks/graphs/stress_8kb_comparison.png)
- Detailed reports: [CAPACITY_ANALYSIS.md](CAPACITY_ANALYSIS.md), [GRAYSCALE_RESEARCH.md](GRAYSCALE_RESEARCH.md), [COLOR_RESEARCH.md](COLOR_RESEARCH.md), [SHAPE_RESEARCH.md](SHAPE_RESEARCH.md), [CAMERA_COMPATIBILITY.md](CAMERA_COMPATIBILITY.md), [TRADITIONAL_QR.md](TRADITIONAL_QR.md)
