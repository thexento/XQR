# XQR — Consolidated Benchmark Results

Instead of hunting through dozens of CSV/JSON files, this page brings every **verified** XQR result together in one place.
All original raw files are preserved untouched in [`raw/simulation/`](raw/simulation/) and [`raw/smartphone/`](raw/smartphone/),
and the combined machine-readable bundle lives in [`all_results.json`](all_results.json).

> **Metric definitions**: see [`terms.md`](../../terms.md) (explains `SER`, `Wilson 95% CI`, `LAB` vs `RGB`, `Pooled`, `ECC`, and every CSV column).
> **Evidence labels**: `Theoretical` · `Digitally tested` · `Simulated` · `Smartphone tested` (`capture_medium = screen`).
> **Printed-paper (`Physically tested`)**: **None performed.**

---

## 1. Real Smartphone Screen Captures — Verified (5 Devices, 217 Photos) [`Smartphone tested`, `screen`]

**Decoder**: **`v0.9.2`** (blind Sobel edge-energy local lattice snapping + 9-point alignment phase lock + tight 3×3 centre sampling + 3-iter core-margin colour EM).
**Verified devices (3 brands, Android 11 / 15 / 16 / 17)**: Xiaomi `2404ARN45A`, Xiaomi `23053RN02A`, realme `RMX3990`, Samsung `SM-A105F`, Samsung `SM-A556E`.
**Finder detection**: **`198 / 199 (99.5%)`** across `217` real photos.

| Case | `2404ARN45A` | `23053RN02A` | `RMX3990` | `SM-A105F` | `SM-A556E` | Pooled LAB (Wilson 95% CI) | Pooled RGB (Wilson 95% CI) | SER (LAB / RGB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `qr_v40_l` | 1/3 | — | 0/3 | 1/4 | 3/8 | **5/18 (27.8%)** `[12.5%, 50.9%]` | — | `—` |
| `binary_n2_e15` | 3/3 | — | 1/2 | 4/4 | 6/8 | **14/17 (82.4%)** `[59.0%, 93.8%]` | — | `0.0152` |
| `gray_n4_e15` | 1/3 | — | 1/2 | 0/4 | 0/7 | **2/16 (12.5%)** `[3.5%, 36.0%]` | — | `0.0865` |
| `gray_n6_e15_8k` | 0/3 | — | 0/2 | 0/4 | 0/7 | **0/16 (0.0%)** `[0.0%, 19.4%]` | — | `0.2037` |
| `color_n6_print_e15_8k` | 3/8 | 5/5 | 0/3 | 0/4 | 2/7 | **10/27 (37.0%)** `[21.5%, 55.8%]` | 13/27 (48.1%) `[30.7%, 66.0%]` | `0.0186` / `0.0190` |
| `color_n7_print_e20_8k` | 2/5 | 5/5 | 2/2 | 0/4 | 0/7 | **9/23 (39.1%)** `[22.2%, 59.2%]` | 10/23 (43.5%) `[25.6%, 63.2%]` | `0.0170` / `0.0178` |
| `color_n8_print_e25_8k` | 8/8 | 5/5 | 2/3 | 4/4 | 6/7 | **25/27 (92.6%)** `[76.6%, 97.9%]` | 22/27 (81.5%) `[63.3%, 91.8%]` | `0.0196` / `0.0459` |
| `color_n8_print_e27_8k` | 5/5 | 5/5 | 2/2 | 3/4 | 6/7 | **21/23 (91.3%)** `[73.2%, 97.6%]` | 18/23 (78.3%) `[58.1%, 90.3%]` | `0.0236` / `0.0518` |
| `color_n8_maxsep_e25_8k` | 7/7 | 5/5 | 3/3 | 0/4 | 0/7 | **15/26 (57.7%)** `[39.0%, 74.5%]` | 17/26 (65.4%) `[46.2%, 80.6%]` | `0.0411` / `0.0457` |
| `color_n8_maxsep_e27_8k` | 5/5 | 5/5 | 3/3 | 0/4 | 1/7 | **14/24 (58.3%)** `[38.8%, 75.5%]` | 15/24 (62.5%) `[42.7%, 78.8%]` | `0.0375` / `0.0495` |

- **Cross-brand winner (`8,192 B` raw)**: **`color_n8_print_e25_8k`** (`25/27 = 92.6%` LAB) and **`color_n8_print_e27_8k`** (`21/23 = 91.3%` LAB) — **`46/50 (92.0%)` combined across all 5 phones!**
- **Palette portability insight**: `maxsep` hit **`23/23 (100%)`** on Xiaomi + realme, yet collapsed to **`1/22 (4.5%)`** on Samsung ISPs (`SM-A105F` + `SM-A556E`). The softer **`print` palette + CIELAB** generalised cleanly across all 3 brands.
- **Full 5-device blind decoder ablation (`v0.9.0 → v0.9.1 → v0.9.2`, all 199 real XQR photos, [`ablation_5devices_summary.json`](raw/smartphone/ablation_5devices_summary.json))**:
  - All XQR captures (CIELAB): **`18/199 (9.0%) → 61/199 (30.7%) → 110/199 (55.3%)`**.
  - Target 8 KiB (`color_n8_print` @ 25–27% ECC): **`14/50 (28.0%) → 23/50 (46.0%) → 46/50 (92.0%)`** (unseen Samsung devices: **`0/22 → 0/22 → 19/22 = 86.4%`**).
- Detailed per-device reports: [`raw/smartphone/SMARTPHONE_REPORT.md`](raw/smartphone/SMARTPHONE_REPORT.md).
- Charts: [`smartphone_five_device_8k.png`](../graphs/smartphone_five_device_8k.png) · [`ablation_5devices.png`](../graphs/ablation_5devices.png) · [`smartphone_decoder_evolution.png`](../graphs/smartphone_decoder_evolution.png).

### Pending / Unverified Devices (NOT Included in Metrics)

| Device | Status | Reason excluded |
|---|---|---|
| OnePlus Nord CE4 | *Unverified — no raw data* | Author reported informal successful runs, but no captured photos, CSV trial logs, SER values, or EXIF metadata are present in the repository. **Re-run `scripts/run_smartphone_bench.py` (or share logs) to add measured rows.** |
| Nothing Phone (4a) | *Unverified — no raw data* | Same as above: no raw photos, CSV logs, SER, or EXIF available. Excluded to keep all reported statistics strictly verifiable. |

---

## 2. Theoretical Capacity Table (177×177, ECC 15%) [`Theoretical`]

| `N` | Data modules `M` | Packing `(k, b)` | Bits/sym | Raw bytes `T` | Usable @15% ECC | Parity | RS blocks | Fits 8 KiB raw? |
|---:|---:|---|---:|---:|---:|---:|---:|:---:|
| 2 | 30,147 | `(1, 1)` | 1.0000 | 3,768 | **3,203** | 565 | 27 | No |
| 3 | 30,139 | `(12, 19)` | 1.5833 | 5,963 | **5,069** | 894 | 43 | No |
| 4 | 30,131 | `(1, 2)` | 2.0000 | 7,532 | **6,402** | 1,130 | 54 | No |
| 5 | 30,123 | `(28, 65)` | 2.3214 | 8,734 | **7,424** | 1,310 | 62 | No |
| 6 | 30,115 | `(12, 31)` | 2.5833 | 9,722 | **8,264** | 1,458 | 69 | Yes |
| 7 | 30,107 | `(31, 87)` | 2.8065 | 10,559 | **8,975** | 1,584 | 75 | Yes |
| 8 | 30,099 | `(1, 3)` | 3.0000 | 11,287 | **9,594** | 1,693 | 80 | Yes |
| 9 | 30,091 | `(6, 19)` | 3.1667 | 11,910 | **10,123** | 1,787 | 85 | Yes |
| 10 | 30,083 | `(28, 93)` | 3.3214 | 12,485 | **10,612** | 1,873 | 89 | Yes |
| 12 | 30,067 | `(12, 43)` | 3.5833 | 13,464 | **11,444** | 2,020 | 96 | Yes |
| 16 | 30,035 | `(1, 4)` | 4.0000 | 15,017 | **12,764** | 2,253 | 107 | Yes |

Charts: [`capacity_vs_states.png`](../graphs/capacity_vs_states.png) · [`xqr_vs_qr_capacity.png`](../graphs/xqr_vs_qr_capacity.png).

---

## 3. Multi-Seed Simulation & JAB Code 2.0.0 Baseline [`Simulated`]

### 3.1 JAB Code 2.0.0 vs. XQR `v0.9.2` (`ISO/IEC 23634`, 987 Trials, `scale=6`, `n=20`/cell)

Single-symbol JAB Code (`145 × 145`) caps at **`4,772 B`** (`ECC=1`) / **`4,245 B`** (`ECC=3`) and cannot store 8 KiB in one symbol ([`jabcode_capacity.csv`](raw/simulation/jabcode_capacity.csv)). Full trial data: [`jabcode_vs_xqr_summary.json`](raw/simulation/jabcode_vs_xqr_summary.json) · chart: [`jabcode_vs_xqr.png`](../graphs/jabcode_vs_xqr.png).

| Config | `clean` | `camera_mild` | `camera_mod` | `camera_severe` | `bayer+JPEG75` | `cmyk+cam_m` | `motion_3` | `motion_5` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| JAB 1-sym `E1` (4 KB, 37% LDPC) | 1/1 | 20/20 | 11/20 (55%) | 0/20 (0%) | 20/20 | 19/20 | 15/20 | 13/20 |
| JAB 1-sym `E3` (4 KB, 45% LDPC) | 1/1 | 20/20 | 13/20 (65%) | 0/20 (0%) | 20/20 | 19/20 | 20/20 | 12/20 |
| JAB 2-sym `E1` (8 KiB, 37% LDPC) | 1/1 | 6/20 (30%) | 2/20 (10%) | 0/20 (0%) | 9/20 | 6/20 | 16/20 | 12/20 |
| JAB 2-sym `E3` (8 KiB, 45% LDPC) | 1/1 | 4/20 (20%) | 1/20 (5%) | 0/20 (0%) | 9/20 | 7/20 | 17/20 | 8/20 |
| **XQR `N=8 print E25/E27` (8 KiB)** | 1/1 | **20/20** | **20/20** | **18/20 (90%)** | **20/20** | **20/20** | **20/20** | **20/20** |

### 3.2 Multi-Seed XQR `v0.9.0` Summary (`n = 20` seeds/condition, Wilson 95% CI)

| Config | Payload | `camera_mild` | `camera_moderate` | `camera_severe` | `bayer_jpeg_q75` | `cmyk_cam_mild` | `motion_blur_5` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `gray_n4_e15_6k` | 6,000 B | 20/20 (100%) | 20/20 (100%) | **20/20 (100%)** | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) |
| `gray_n6_e15_8k` | 8,192 B | 20/20 (100%) | 20/20 (100%) | **11/20 (55%)** | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) |
| `color_n6_print_e15_8k` | 8,192 B | 20/20 (100%) | 20/20 (100%) | **20/20 (100%)** | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) |
| `color_n8_print_e25_8k` | 8,192 B | 20/20 (100%) | 20/20 (100%) | **14/20 (70%)** | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) |
| `color_n8_maxsep_e25_8k` | 8,192 B | 20/20 (100%) | 20/20 (100%) | **19/20 (95%)** | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) |

- **QR V40 baseline (`segno` + `zbarimg`)**: `16/24` simulated trials passed (`camera_mild` & `camera_moderate` perspective jitters failed).
- Full multi-seed + `scale × ECC` tables: [`raw/simulation/MULTISEED_REPORT.md`](raw/simulation/MULTISEED_REPORT.md) · [`raw/simulation/REPORT.md`](raw/simulation/REPORT.md).
- Charts: [`multiseed_pass_rates_ci.png`](../graphs/multiseed_pass_rates_ci.png) · [`multiseed_ser_curves.png`](../graphs/multiseed_ser_curves.png) · [`scale_ecc_heatmap.png`](../graphs/scale_ecc_heatmap.png) · [`compression_ratios.png`](../graphs/compression_ratios.png) · [`grayscale_degradation.png`](../graphs/grayscale_degradation.png) · [`color_palettes_degradation.png`](../graphs/color_palettes_degradation.png) · [`shape_hybrid_scale_degradation.png`](../graphs/shape_hybrid_scale_degradation.png) · [`stress_8kb_comparison.png`](../graphs/stress_8kb_comparison.png).

---

## 4. Compression Snapshot (Best Codec per Dataset) [`Digitally tested`]

| Dataset | Original | Best codec | Compressed | Ratio | Fits N=2 / N=4 / N=6 / N=8 (@15%) |
|---|---:|---|---:|---:|:---:|
| `sample_archive.zip` | 1,480 B | `lzma2` | 1,390 B | 0.9392 | Y / Y / Y / Y |
| `sample_doc.pdf` | 1,457 B | `brotli` | 330 B | 0.2265 | Y / Y / Y / Y |
| `sample_image.png` | 11,796 B | `none` | 11,796 B | 1.0000 | N / N / N / N |
| `sample_json.json` | 8,192 B | `brotli` | 476 B | 0.0581 | Y / Y / Y / Y |
| `sample_photo.jpg` | 4,470 B | `lzma2` | 4,262 B | 0.9535 | N / Y / Y / Y |
| `sample_random_8k.bin` | 8,192 B | `none` | 8,192 B | 1.0000 | N / N / Y / Y |
| `sample_repeated_8k.txt` | 8,192 B | `brotli` | 54 B | 0.0066 | Y / Y / Y / Y |
| `sample_source.py` | 8,192 B | `brotli` | 2,033 B | 0.2482 | Y / Y / Y / Y |
| `sample_text.txt` | 8,192 B | `brotli` | 610 B | 0.0745 | Y / Y / Y / Y |

---

## 5. Folder Layout

```text
benchmarks/results/
├── README.md              Consolidated summary report
├── all_results.json       Combined machine-readable JSON of verified summaries
└── raw/
    ├── simulation/        CSV/JSON/MD from run_benchmarks.py, run_multiseed_benchmarks.py, run_jabcode_benchmark.py
    └── smartphone/        Per-phone CSV/JSON/MD from run_smartphone_bench.py, decode_capture_runs.py, run_5device_ablation.py
```
