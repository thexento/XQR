# XQR Benchmark & Report Glossary (`terms.md`)

A  guide to every metric, abbreviation, and CSV column used across XQR's reports (e.g., [SMARTPHONE_REPORT.md](benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md), [MULTISEED_REPORT.md](benchmarks/results/raw/simulation/MULTISEED_REPORT.md), [FEASIBILITY_REPORT.md](research/FEASIBILITY_REPORT.md)) and raw data files under `benchmarks/results/`.

---

## 1. Report & Metric Terms

| Term | Meaning |
|---|---|
| **`Pooled`** | Combined results from multiple devices into one larger sample. With 5 shots per phone across 2 phones, `Pooled` = `5 + 5 = 10` shots per configuration. |
| **`LAB` (CIELAB)** | A perceptual color space (`L*` = lightness, `a*` = green↔red, `b*` = blue↔yellow). The decoder measures color distance in `LAB` to decide which palette state each square belongs to. |
| **`RGB`** | Red, Green, Blue brightness channels (normalized so black = `0`, white = `1`). In real phone screen captures, normalized `RGB` often beat `LAB` because `LAB`'s nonlinear math amplifies sensor noise in dark colors. |
| **`Wilson 95% CI`** | **Wilson score 95% Confidence Interval.** For small pass/fail counts (e.g., `10/10`), it gives the realistic range of the true long-term success rate. `10/10 [72.2%, 100.0%]` means *"we got 100% on 10 shots; with 95% confidence the true rate lies between 72.2% and 100%."* More shots narrow the range. |
| **`SER`** | **Symbol Error Rate** — the fraction of the ~30,100 data modules guessed wrong **before** Reed–Solomon error correction repairs them. `0.01` = `1%` (~301 wrong squares); `0.00073` = `0.073%` (~22 wrong squares). **Lower is better.** A shot with `SER = 0.02` can still **PASS 100%** if ECC fixes all errors. |
| **`print` vs. `maxsep`** | The two hardcoded color palette families. `print` uses softer hues easier for printers; `maxsep` pushes colors (e.g., pure blue `(0,0,255)`, pure green `(0,255,0)`) as far apart as mathematically possible in sRGB. |
| **`ECC` (`e15`, `e20`, `e25`, `e27`)** | **Error Correction Code percentage** — the share of the symbol's byte capacity reserved for Reed–Solomon parity/backup bytes instead of payload. Higher ECC repairs more errors, leaving slightly less room for data (`N=8 @ 25%` holds `8,465 B`; `N=8 @ 27%` holds `8,240 B`). |
| **`N` (`states`)** | Number of distinct colors, grayscale levels, or shapes each module can take. `N=8` stores `3` bits per module (`log2(8) = 3`). |
| **`v0.9.0` vs. `v0.9.1`** | Decoder versions. `v0.9.0` uses basic perspective warp + 8-cell calibration strip. `v0.9.1` adds 100% blind **9-point quadratic residual warp** (lens barrel distortion), **tight 3×3 center sampling** (reduces neighbor color bleed), and **3-iteration core-margin colour EM** (fixes calibration-strip drift). |

### Evidence Labels

| Label | Meaning |
|---|---|
| `Theoretical` | Derived purely from layout geometry and mathematics |
| `Digitally tested` | Lossless software encode → decode round-trip (no degradation) |
| `Simulated` | Digitally generated image degraded by software transforms (`src/xqr/simulation/degrade.py`) |
| `Physically tested` | Printed on physical paper and photographed *(none performed yet)* |
| `Smartphone tested` | Photographed using a real smartphone camera (`capture_medium = screen` for laptop display captures) |

---

## 2. CSV Columns Explained

### 2.1 Trial-Level CSVs
*(One row = one real photo or one simulated trial; e.g., `smartphone_*_trials.csv`, `multiseed_trials.csv`, `scale_ecc_trials.csv`)*

| Column | Meaning |
|---|---|
| `label` | Evidence level tag (see table above). |
| `capture_medium` | `screen` = smartphone photographed a laptop display (not printed paper). |
| `device_model` / `android_version` | Phone manufacturer/model and Android OS version read via `adb`. |
| `case_id` / `config` | Short identifier for the tested setup (e.g., `color_n8_print_e27_8k`). |
| `kind` | Symbol modality: `binary`, `grayscale`, `color`, `shape`, `hybrid`, or `qr_v40_baseline`. |
| `states` | Number of states per module (`N`). |
| `color_family` | `print`, `maxsep`, or `none`. |
| `ecc_pct` | Percentage of total capacity allocated to Reed–Solomon parity bytes. |
| `payload_bytes` | Size of the original input payload (`8192` = 8 KiB). |
| `repeat_idx` / `seed` | Repeat index (e.g., 1–5) or fixed random seed for reproducible simulation. |
| `photo_file` | Saved JPEG filename (stored locally under gitignored `benchmarks/datasets/generated/smartphone_captures/`). |
| `success` / `success_rgb` | `True` only if the **entire** payload was recovered byte-for-byte identical and passed CRC-16. (`success` uses the default `LAB` path; `success_rgb` uses normalized `RGB`.) |
| `ser` / `ser_rgb` | Symbol Error Rate before ECC for `LAB` and `RGB` (`-1.0` = not applicable, e.g., `zbarimg` QR baseline or missed capture). |
| `rs_failed_blocks` | Number of Reed–Solomon blocks with too many errors to recover (`0` = all blocks repaired, decode succeeded). |
| `rs_corrected_bytes` | Total corrupted bytes successfully repaired by Reed–Solomon in that shot. |
| `detect_method` | Grid locator used (`finder-contours` = normal 3-finder detection, `bbox-fallback` = clean-image backup, `zbarimg` = baseline QR decoder). |
| `capture_ms` | Milliseconds from triggering the phone shutter via `adb` until the JPEG finished writing. |
| `decode_ms` | Milliseconds for the laptop to detect, rectify, calibrate, classify, RS-decode, and verify CRC. |
| `exif_iso` | Camera ISO sensitivity from photo EXIF (higher ISO generally means more sensor noise; e.g., Phone #2 `125–198`, Phone #1 `204–310`). |
| `exif_exposure` | Shutter exposure time in seconds (`0.020001` ≈ `1/50 s`). |
| `exif_res` | Saved photo resolution in pixels (`4000x3000` or `4080x3072`). |
| `error` | Human-readable failure reason if `success` is `False` (empty when passed). |

*Note: Re-score CSVs (`*_v091_trials.csv`) prefix original columns with `orig_` and new decoder columns with `v091_` (e.g., `orig_ser`, `v091_ser_lab`, `v091_ser_rgb`).*

### 2.2 Summary CSVs
*(One row = all trials of a configuration aggregated together; e.g., `multiseed_summary.csv`, `scale_ecc_summary.csv`)*

| Column | Meaning |
|---|---|
| `n_trials` / `n_pass` | Total attempts (`n`) and exact byte-for-byte recoveries (`k`). |
| `pass_rate` | `n_pass / n_trials` as a decimal (`0.95` = `95%`). |
| `ci95_low` / `ci95_high` | Lower and upper bounds of the Wilson 95% Confidence Interval. |
| `ser_mean` / `ser_sd` / `ser_median` | Average SER, standard deviation (shot-to-shot spread), and median SER. |
| `decode_ms_mean` / `decode_ms_sd` | Average decode latency (ms) and standard deviation. |

### 2.3 Capacity & Compression CSVs
*(e.g., `capacity.csv`, `compression.csv`, `stress_8kb.csv`)*

| Column | Meaning |
|---|---|
| `data_modules` (`M`) | Number of grid cells available for data after finders, separators, timing, alignment patterns, header, and calibration strip (`M(N) = 30,163 - 8N`). |
| `packing_k`, `packing_b` | Exact block coding parameters: every `k` base-`N` modules encode `b = floor(log2(N^k))` whole bits. |
| `bits_per_symbol` | Effective rate `b / k` bits carried per module (always `≤ log2(N)`). |
| `raw_bytes` (`T`) | Total whole-byte capacity before subtracting ECC parity. |
| `data_bytes` (`D`) / `parity_bytes` (`P`) | Usable payload bytes vs. Reed–Solomon backup bytes (`D + P = T`). |
| `rs_blocks` | Number of independent interleaved Reed–Solomon blocks (`D_i ≤ 120`, `D_i + P_i ≤ 255`). |
| `fits_8kib_raw` | `True` if `data_bytes >= 8192` without compression. |
| `ratio` / `savings_pct` | `compressed_bytes / original_bytes` (lower = better compression) and percentage of size saved. |
| `occupancy_pct` | How full the symbol's data capacity is: `100 × compressed_bytes / data_capacity_bytes`. |
