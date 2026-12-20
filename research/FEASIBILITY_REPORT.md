# XQR Feasibility Report: Can ~8 KB Fit in a Single 177×177 Scan?

> **Date**: 2026-12-19 | **Branch**: `research/xqr-feasibility`
> **Evidence labels used**: `Theoretical`, `Digitally tested`, `Simulated`.
> **NOT performed**: `Physically tested`, `Smartphone tested`.

## Executive Answer

**Conditionally YES in digital/simulated testing — NOT YET PROVEN for real smartphone camera scanning.**

1. **Incompressible ~8 KiB (8,192 B) raw payload** [`Theoretical` / `Digitally tested` / `Simulated`]:
   - **Impossible** with `N ≤ 4` states even at **0% ECC** (`N=4` ceiling is `7,532 B`).
   - **Not reliable** with `N = 5` without cutting ECC below 6.2%.
   - **Achievable** starting at **`N = 6` @ 15% ECC** (`8,264 B` usable, `99.13%` occupied) and comfortably achieved at **`N = 8` @ 25% ECC** (`8,465 B` usable, `96.77%` occupied).
   - Under our `Simulated` camera pipeline (`scale=6`), **`color N=8 @ 25% ECC`**, **`color N=6 @ 15% ECC`**, and **`grayscale N=6 @ 15% ECC`** all achieved **6 / 6** exact recoveries (clean, JPEG 4:2:0 Q75, Gaussian noise σ=8, and mild/moderate/severe simulated camera warps + gradients + colour casts).
2. **Compressible ~8 KiB payload** (JSON, source code, prose, PDF) [`Digitally tested`]:
   - Explicitly **separate** from raw capacity: `brotli` compresses `sample_json.json` (`8,192 B → 476 B`, `5.8%`). Even **binary `N=2 @ 15% ECC`** (`3,203 B` capacity) carries it at `14.9%` occupancy and passes every simulated degradation.
3. **Real smartphone compatibility**: **UNPROVEN**.
   - This environment is headless; no physical print, screen, or smartphone scan was performed.
   - Real ink/toner gamut clipping, Bayer demosaicing, local HDR, specular glare, and handheld motion blur are **not** captured in software simulations and disproportionately penalize `N = 6..8` multi-state palettes.

## Evidence Summary by Modality

> **Single-seed vs. Multi-seed note**: In the initial 1-seed stress test (`stress_8kb.csv`), `gray_n6 @15%`, `color_n6 print @15%`, and `color_n8 print @25%` each passed 6/6. Follow-up multi-seed testing (`n = 20` seeds/condition, [`MULTISEED_REPORT.md`](../benchmarks/results/MULTISEED_REPORT.md)) exposed substantial variance under `camera_severe`:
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

- Zero `Physically tested` or `Smartphone tested` data.
- `print` vs `maxsep` palette trade-off is unresolved without physical printer gamut tests.
- Header `uint16` length fields cap payloads at `65,535 B`.
- No rotation-invariant alignment search for severe 90°/180°/270° camera skew (current finder ordering handles upright/tilted orientation).
- **Do not market XQR as smartphone-ready or 8 KB-proven in the physical world** until the hardware validation protocol in [CAMERA_COMPATIBILITY.md](CAMERA_COMPATIBILITY.md) is completed.

## Supporting Artifacts

- Results: [benchmarks/results/summary.json](../benchmarks/results/summary.json), [REPORT.md](../benchmarks/results/REPORT.md)
- Charts: [capacity_vs_states.png](../benchmarks/graphs/capacity_vs_states.png), [xqr_vs_qr_capacity.png](../benchmarks/graphs/xqr_vs_qr_capacity.png), [stress_8kb_comparison.png](../benchmarks/graphs/stress_8kb_comparison.png)
- Detailed reports: [CAPACITY_ANALYSIS.md](CAPACITY_ANALYSIS.md), [GRAYSCALE_RESEARCH.md](GRAYSCALE_RESEARCH.md), [COLOR_RESEARCH.md](COLOR_RESEARCH.md), [SHAPE_RESEARCH.md](SHAPE_RESEARCH.md), [CAMERA_COMPATIBILITY.md](CAMERA_COMPATIBILITY.md), [TRADITIONAL_QR.md](TRADITIONAL_QR.md)
