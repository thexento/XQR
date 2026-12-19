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

| Modality | Raw @15% ECC | Fits 8 KiB raw? | Min clean scale | Simulated 8 KiB stress | Honest verdict |
|---|---:|:---:|---:|---:|---|
| QR V40-L baseline | 2,953 B | No | — | N/A | Industry baseline; proven on real phones |
| XQR `binary` (`N=2`) | 3,203 B | No (compressible only) | ≤ 4 px | 6/6 (`json` + brotli) | Strongest physical prospect, +8.5% over QR V40-L |
| XQR `grayscale` (`N=4`) | 6,402 B | No (compressible only) | ≤ 4 px | 6/6 (`json` + brotli) | Robust in sim (19/19), below raw 8 KiB |
| XQR `grayscale` (`N=6`) | 8,264 B | **Yes** | ≤ 4 px | **6/6** (`raw`, 99.1% full) | Promising in sim; print linearity risk |
| XQR `color` (`N=6`, `print`) | 8,264 B | **Yes** | ≤ 4 px | **6/6** (`raw`, 99.1% full) | Strong simulated candidate |
| XQR `color` (`N=8`, `print`, 25% ECC) | 8,465 B | **Yes** | ≤ 4 px | **6/6** (`raw`, 96.8% full) | **Best overall simulated 8 KiB config** |
| XQR `shape` (`N=4`) | 6,402 B | No | 8–12 px | N/A | Too fragile under blur; needs huge px/module |
| XQR `hybrid` (`N=8`, shape×2-tone) | 9,594 B | **Yes** | 12 px | 4/6 (failed mod/sev cam) | High capacity, poor robustness vs colour |

## Best Recommended Configuration for Physical Follow-Up

1. **Primary raw 8 KiB candidate**: `color`, `N=8`, `ECC 25%` (`8,465 B` capacity), tested with **both** `print` and `maxsep` palettes across laser/inkjet prints and OLED/LCD screens.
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
