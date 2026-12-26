# XQR Benchmark & Report Glossary (`terms.md`)

A concise reference for every metric, abbreviation, and CSV column used across XQR's reports ([`SMARTPHONE_REPORT.md`](benchmarks/results/raw/smartphone/SMARTPHONE_REPORT.md), [`MULTISEED_REPORT.md`](benchmarks/results/raw/simulation/MULTISEED_REPORT.md), [`FEASIBILITY_REPORT.md`](research/FEASIBILITY_REPORT.md)) and machine-readable datasets under [`benchmarks/results/`](benchmarks/results/README.md).

---

## 1. Report & Metric Terms

| Term | Meaning |
|---|---|
| **`Pooled`** | Combined results across multiple devices into one larger sample (e.g., across all 5 Android smartphones, `color_n8_print_e25_8k` pools `n = 27` real photos). |
| **`LAB` (CIELAB)** | Perceptual colour space (`L*` lightness, `a*` green↔red, `b*` blue↔yellow). Default classifier space because it generalizes better across camera brands (e.g., Samsung `SM-A105F` `print N=8`: `7/8` LAB vs. `0/8` RGB). |
| **`RGB`** | Normalized red, green, blue channels (`black = 0`, `white = 1`). Can yield slightly lower SER on specific sensors (e.g., Xiaomi), but is less portable across ISPs than CIELAB. |
| **`Wilson 95% CI`** | **Wilson score 95% Confidence Interval.** For small binomial counts (e.g., `46/50`), bounds the plausible true success rate (`[81.2%, 96.9%]`). Larger sample sizes narrow the interval. |
| **`SER`** | **Symbol Error Rate** — fraction of the ~30,100 data modules misclassified **before** Reed–Solomon error correction repairs them. `0.01` = `1%` (~301 modules). **Lower is better.** A shot with `SER = 0.02` can still pass byte-for-byte if ECC corrects every block. |
| **`print` vs. `maxsep`** | The two hardcoded colour palette families. `print` uses softer hues safer for tone-mapping/gamut boundaries; `maxsep` pushes colours to sRGB primaries/secondaries (higher theoretical `ΔE`, but clips severely on Samsung ISPs). |
| **`ECC` (`e15`, `e20`, `e25`, `e27`)** | **Error Correction Code percentage** — share of total byte capacity reserved for Reed–Solomon parity bytes. Higher ECC repairs more errors at the cost of payload room (`N=8 @ 25%` holds `8,465 B`; `N=8 @ 27%` holds `8,240 B`). |
| **`N` (`states`)** | Number of distinct colours, grayscale levels, or shapes per module (`N=8` stores `3` bits/module). |
| **`v0.9.0` / `v0.9.1` / `v0.9.2`** | Blind decoder versions. `v0.9.0`: fixed box sampling + 8-cell calibration strip medians. `v0.9.1`: **9-point quadratic residual warp** + tight `3×3` centre sampling + 3-iter **core-margin colour EM**. `v0.9.2`: **blind Sobel edge-energy local lattice snapping** (`11×11` tiles, parabolic sub-pixel refinement, phase-locked to the 9-pt alignment prior). |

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
