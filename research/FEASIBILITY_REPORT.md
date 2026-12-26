# XQR Feasibility Report

> **Version**: `v0.9.3` | **Date**: 2026-12-26 | **Paper**: [`xqr_paper.pdf`](../xqr_paper.pdf) (DOI: [`10.5281/zenodo.25656053`](https://doi.org/10.5281/zenodo.25656053))
> **Evidence tiers used**: `Theoretical` · `Digitally tested` · `Simulated` · `Smartphone tested` (`capture_medium=screen`).
> **Not performed**: `Physically tested` (printed paper), iOS captures, real-smartphone JAB Code captures.

## Executive Summary

**Yes for Android smartphone screen-to-camera capture — unproven for printed paper.**

A single fixed `177 × 177` QR-sized symbol can reliably carry **8 KiB (8,192 B) of incompressible binary payload** from a single laptop-screen photograph on modern and budget Android smartphones using **`color`, `N=8`, `print` palette, 25–27% RS ECC**, classified in **CIELAB** with blind **Sobel edge-energy local lattice snapping (`v0.9.2`)**.

| Headline Result | Evidence Tier | Measured Value |
|---|---|---|
| Raw 8 KiB alphabet minimum | `Theoretical` | **`N ≥ 6`** required (`N=4` caps at `7,532 B` at 0% ECC; `N=8 @ 25%` holds `8,465 B`, `@ 27%` holds `8,240 B`) |
| Single-symbol JAB Code 2.0.0 ceiling | `Digitally tested` | `145 × 145` caps at **`4,772 B`** (`ECC=1`) / **`4,245 B`** (`ECC=3`); 8 KiB requires 2 docked symbols |
| JAB Code 2.0.0 vs. XQR `v0.9.2` (`scale=6`) | `Simulated` | XQR `N=8` (8 KiB): **20/20** across 6 conditions, **18/20 (90%)** `camera_severe` vs. **0/20** JAB Code 1-sym & 2-sym |
| Finder detection (5 phones, 217 photos) | `Smartphone tested` | **`198/199 (99.5%)`** XQR vs. **`5/18 (27.8%)`** QR V40-L (`zbarimg`); `binary_n2_e15`: **`14/17 (82.4%)`** |
| Target 8 KiB (`color_n8_print`, 25–27% ECC) | `Smartphone tested` | **`46/50 (92.0%)`**, Wilson 95% CI `[81.2%, 96.9%]` (`e25`: `25/27`, `e27`: `21/23`) |
| Blind ablation (`v0.9.0 → v0.9.1 → v0.9.2`) | `Smartphone tested` | All 199 XQR photos: **`18/199 (9.0%) → 61/199 (30.7%) → 110/199 (55.3%)`**; target 8 KiB: **`28.0% → 46.0% → 92.0%`** |
| Cross-brand palette (`maxsep` vs. `print`) | `Smartphone tested` | `maxsep`: **`23/23 (100%)`** on Xiaomi + realme, **`1/22 (4.5%)`** on Samsung ISPs |
| Grayscale on LCD screen (`N=4, 6`) | `Smartphone tested` | `gray_n4_e15`: **`2/16 (12.5%)`**; `gray_n6_e15_8k`: **`0/16 (0.0%)`** (display gamma compression) |
| Compressible 8 KiB (`sample_json.json`) | `Digitally tested` | `brotli` compresses to **`476 B (5.8%)`**, fitting binary `N=2 @ 15% ECC` |

## Modality Comparison

| Modality | Usable @15% ECC | Fits 8 KiB raw? | Min clean scale | Multi-seed `camera_severe` (`n=20`, `v0.9.0`) | Real screen verdict (`v0.9.2`) |
|---|---:|:---:|---:|---:|---|
| QR V40-L baseline | 2,953 B | No | — | N/A | `5/18 (27.8%)` via `zbarimg` |
| XQR `binary` (`N=2`) | 3,203 B | No (compressible only) | ≤ 4 px | — | `14/17 (82.4%)` |
| XQR `grayscale` (`N=4`) | 6,402 B | No (compressible only) | ≤ 4 px | `20/20` (6,000 B ref) | `2/16 (12.5%)` — display gamma squeeze |
| XQR `grayscale` (`N=6`) | 8,264 B | Yes | ≤ 4 px | `11/20 (55.0%)` | `0/16 (0.0%)` — fails on LCD screens |
| XQR `color` (`N=6`, `print`) | 8,264 B | Yes | ≤ 4 px | `20/20 (100.0%)` | `10/27 (37.0%)` — ECC too thin |
| XQR `color` (`N=8`, `print`, 25–27%) | 8,465 / 8,240 B | Yes | ≤ 4 px | `14/20` (`v0.9.0`), `18/20` (`v0.9.2`) | **`46/50 (92.0%)` — recommended** |
| XQR `color` (`N=8`, `maxsep`, 25–27%) | 8,465 / 8,240 B | Yes | ≤ 4 px | `19/20` (`v0.9.0`), `18/20` (`v0.9.2`) | `29/50 (58.0%)` — fails on Samsung ISPs |
| XQR `shape` (`N=4`) | 6,402 B | No | 10–12 px | N/A | Not tested on phone (needs ~2,000 px) |
| XQR `hybrid` (`N=8`, shape × 2-tone) | 9,594 B | Yes | 12 px | `4/6` (1-seed) | Not tested on phone (fragile to blur) |

## Key Engineering Lessons

1. **Simulation over-optimism on `N=6 @ 15%`**: Multi-seed simulation ranked `color_n6_print_e15_8k` highest (`20/20`), yet real smartphone variance dropped it to `10/27 (37.0%)`. Extra RS parity headroom (`N=8 @ 25–27%`) beat minimal-state efficiency across all five devices.
2. **ISP clipping breaks `maxsep` on Samsung**: Although `maxsep` has higher theoretical CIELAB separation (`74.27` vs. `47.91`), Samsung's tone mapping clipped saturated blues/greens/cyans (`1/22 = 4.5%` vs. `23/23 = 100%` on Xiaomi + realme). `print` + CIELAB remained portable across every brand.
3. **Blind geometric recovery generalizes zero-shot**: Adding `v0.9.2` Sobel edge-energy lattice snapping (tuned only on Xiaomi #1) raised target 8 KiB `color_n8_print` recovery on unseen Samsung devices from **`0/22` (`v0.9.0`/`v0.9.1`) to `19/22 (86.4%)`**.
4. **Compression vs. raw capacity**: Compression lets even `binary N=2` carry 8 KiB of structured text/JSON/code (`brotli` ratios `0.007–0.248`). Pre-compressed/random data (`ZIP`, `JPEG`, `PNG`, random bytes) still requires `N ≥ 6`.

## Open Risks & Untested Scope

- **Printed paper (`Physically tested`)**: zero ink/paper tests performed (CMYK gamut compression, dot gain, glare, curl).
- **Device & display coverage**: five Android phones (Xiaomi, realme, Samsung) photographing a single laptop LCD indoors; iOS cameras, OLED PWM-dimmed displays, outdoor glare, and oblique angles >30° remain untested.
- **JAB Code real-device baseline**: official JAB Code 2.0.0 was evaluated under `Digitally tested` and `Simulated` conditions only.
- **Header & latency limits**: `uint16` length fields cap payloads at `65,535 B`; decoding runs off-device in Python (~0.5–1.0 s/image).

## Related Documents

- Paper & data: [`xqr_paper.pdf`](../xqr_paper.pdf) · [`benchmarks/results/README.md`](../benchmarks/results/README.md) · [`SMARTPHONE_REPORT.md`](../benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md) · [`MULTISEED_REPORT.md`](../benchmarks/results/raw/simulation/MULTISEED_REPORT.md)
- Domain reports: [`CAPACITY_ANALYSIS.md`](CAPACITY_ANALYSIS.md) · [`GRAYSCALE_RESEARCH.md`](GRAYSCALE_RESEARCH.md) · [`COLOR_RESEARCH.md`](COLOR_RESEARCH.md) · [`SHAPE_RESEARCH.md`](SHAPE_RESEARCH.md) · [`CAMERA_COMPATIBILITY.md`](CAMERA_COMPATIBILITY.md) · [`TRADITIONAL_QR.md`](TRADITIONAL_QR.md) · [`REFERENCES.md`](REFERENCES.md)
