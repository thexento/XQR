# XQR — Consolidated Benchmark Results

Instead of hunting through dozens of CSV/JSON files, this page brings every **verified** XQR result together in one place.
All original raw files are preserved untouched in [`raw/simulation/`](raw/simulation/) and [`raw/smartphone/`](raw/smartphone/),
and the combined machine-readable bundle lives in [`all_results.json`](all_results.json).

> **Metric definitions**: see [`terms.md`](../../terms.md) (explains `SER`, `Wilson 95% CI`, `LAB` vs `RGB`, `Pooled`, `ECC`, and every CSV column).
> **Evidence labels**: `Theoretical` · `Digitally tested` · `Simulated` · `Smartphone tested` (`capture_medium = screen`).
> **Printed-paper (`Physically tested`)**: **None performed.**

---

## 1. Real Smartphone Screen Captures — Verified [`Smartphone tested`, `screen`]

**Decoder**: `v0.9.1` (blind 9-point quadratic residual warp + tight 3×3 centre sampling + 3-iter core-margin colour EM).
**Verified devices**: Xiaomi `2404ARN45A` (`4000×3000`, ISO `204–310`, `1/50 s`) & Xiaomi `23053RN02A` (`4080×3072`, ISO `125–198`, `1/50 s`), both Android 15.
**Finder + header detection**: **`77 / 77 (100.0%)`** across all captured XQR photos.

| Config (`8,192 B` raw) | Phone #1 (`2404ARN45A`) LAB / RGB | Phone #2 (`23053RN02A`) LAB / RGB | Pooled LAB (Wilson 95% CI) | Pooled RGB (Wilson 95% CI) | Pooled SER (LAB / RGB) |
|---|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | 0/5 / 0/5 | **5/5 / 5/5** | 5/10 `[23.7%, 76.3%]` | **5/10** `[23.7%, 76.3%]` | `0.0137` / **`0.0090`** |
| `color_n7_print_e20_8k` | 0/5 / 0/5 | **5/5 / 5/5** | 5/10 `[23.7%, 76.3%]` | **5/10** `[23.7%, 76.3%]` | `0.0149` / **`0.0112`** |
| `color_n8_print_e25_8k` | 4/5 / 5/5 | **5/5 / 5/5** | 9/10 `[59.6%, 98.2%]` | **10/10** `[72.2%, 100.0%]` | `0.0152` / **`0.0110`** |
| `color_n8_print_e27_8k` | 4/5 / 5/5 | **5/5 / 5/5** | 9/10 `[59.6%, 98.2%]` | **10/10** `[72.2%, 100.0%]` | `0.0143` / **`0.0104`** |
| `color_n8_maxsep_e25_8k` | 5/5 / 3/5 | **5/5 / 5/5** | 10/10 `[72.2%, 100.0%]` | **8/10** `[49.0%, 94.3%]` | `0.0170` / **`0.0139`** |
| `color_n8_maxsep_e27_8k` | 5/5 / 5/5 | **5/5 / 5/5** | 10/10 `[72.2%, 100.0%]` | **10/10** `[72.2%, 100.0%]` | `0.0184` / **`0.0151`** |

- **Pooled totals (`60` raw 8 KiB shots)**: Phone #1 `18/30` (`60%`), Phone #2 **`30/30` (`100%`)**, pooled **`48/60` (`80%`)** in both LAB and RGB.
- **`v0.9.0 → v0.9.1` blind decoder ablation** (same 30 Phone #1 shots): `N=8` LAB jumped from `2/20 (10%)` to **`18/20 (90%)`**; `N=8` RGB hit `18/20 (90%)`.
- **Phone #1 quick baseline**: `qr_v40_l` (`zbarimg`) `1/3 (33%)`, XQR `binary_n2_e15` **`3/3 (100%)`**, `gray_n4`/`gray_n6` `0/3` (display gamma).
- Detailed per-device reports: [`raw/smartphone/SMARTPHONE_REPORT.md`](raw/smartphone/SMARTPHONE_REPORT.md).
- Charts: [`smartphone_two_device_8k.png`](../graphs/smartphone_two_device_8k.png) · [`smartphone_v090_vs_v091.png`](../graphs/smartphone_v090_vs_v091.png).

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

## 3. Multi-Seed Simulation Summary (`n = 20` seeds/condition, Wilson 95% CI) [`Simulated`]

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

```
benchmarks/results/
├── README.md              <- This single combined report
├── all_results.json       <- Single combined JSON of verified summaries
└── raw/
    ├── simulation/        <- Raw CSV/JSON/MD from run_benchmarks.py & run_multiseed_benchmarks.py
    └── smartphone/        <- Raw per-phone CSV/JSON/MD from run_smartphone_bench.py & rescore_smartphone.py
```
