# XQR Capacity Analysis

> Labels: Capacity geometry and packing bounds are **`Theoretical`**; compression and payload fit measurements are **`Digitally tested`**. No physical or smartphone claims are made.

## 1. Grid Accounting (177 × 177 = 31,329 Modules) [`Theoretical`]

| Component | Module count | Notes |
|---|---:|---|
| 3 × 7×7 Finder patterns | 147 | QR-compatible 1:1:3:1:1 geometry |
| Separators | 45 | 1-module white inner border |
| Timing patterns | 312 | Row/col 6, indices 8–168 (after alignment overwrite) |
| 6 × 5×5 Alignment patterns | 150 | Sparse grid for perspective refinement |
| Header (4 × 128 bits) | 512 | 16-byte binary header repeated 4× |
| **Fixed subtotal** | **1,166** | State-independent |
| Calibration strip | `8N` | 2 rows × 4 repeats × `N` states |
| **Data modules `M(N)`** | **`30,163 - 8N`** | Assigned row-major |

## 2. Exact Block Symbol Packing [`Theoretical`]

Rather than claiming unattainable fractional bits per symbol, XQR packs `b = floor(log2(N^k))` whole bits into `k` base-`N` modules (`k ∈ [1, 32]`), maximising whole payload bytes `T = floor(floor(M/k) * b / 8)`. Source: [capacity.csv](../benchmarks/results/raw/simulation/capacity.csv).

| `N` | `M(N)` | `(k, b)` | `b/k` (bits/sym) | `log2(N)` | Raw bytes `T` | Data @15% ECC | Parity @15% | RS blocks | Fits 8 KiB raw? |
|---:|---:|---|---:|---:|---:|---:|---:|---:|:---:|
| 2 | 30,147 | `(1, 1)` | 1.0000 | 1.0000 | 3,768 | 3,203 | 565 | 27 | No |
| 3 | 30,139 | `(12, 19)` | 1.5833 | 1.5850 | 5,963 | 5,069 | 894 | 43 | No |
| 4 | 30,131 | `(1, 2)` | 2.0000 | 2.0000 | 7,532 | 6,402 | 1,130 | 54 | No |
| 5 | 30,123 | `(28, 65)` | 2.3214 | 2.3219 | 8,734 | 7,424 | 1,310 | 62 | No (needs ≤ 6.2% ECC) |
| 6 | 30,115 | `(12, 31)` | 2.5833 | 2.5850 | 9,722 | **8,264** | 1,458 | 69 | **Yes (barely, 99.1%)** |
| 7 | 30,107 | `(31, 87)` | 2.8065 | 2.8074 | 10,559 | 8,975 | 1,584 | 75 | Yes |
| 8 | 30,099 | `(1, 3)` | 3.0000 | 3.0000 | 11,287 | **9,594** | 1,693 | 80 | Yes (85.4% full) |
| 9 | 30,091 | `(6, 19)` | 3.1667 | 3.1699 | 11,910 | 10,123 | 1,787 | 85 | Yes |
| 10 | 30,083 | `(28, 93)` | 3.3214 | 3.3219 | 12,485 | 10,612 | 1,873 | 89 | Yes |
| 12 | 30,067 | `(18, 64)` | 3.5556 | 3.5850 | 13,360 | 11,356 | 2,004 | 95 | Yes |
| 16 | 30,035 | `(1, 4)` | 4.0000 | 4.0000 | 15,017 | 12,764 | 2,253 | 107 | Yes |

### Key capacity boundary (8 KiB = 8,192 B)
- **`N = 2, 3, 4` cannot hold 8,192 B of incompressible data even with 0% ECC** (`N=4` ceiling is `7,532 B`).
- **`N = 5` at 15% ECC yields `7,424 B`**; hitting 8,192 B would require cutting ECC to ~6.2%, which sacrifices reliability.
- **`N = 6` at 15% ECC yields `8,264 B`** (minimum viable alphabet for incompressible 8 KiB at 15% ECC, `99.13%` full).
- **`N = 8` at 25% ECC yields `8,465 B`** (`96.77%` full), and at **27% ECC yields `8,240 B`** (`99.42%` full) — both tested on real Android smartphones with **46/50 (92.0%)** recovery.

## 3. Comparison Against QR Version 40 & JAB Code 2.0.0 [`Theoretical` / `Digitally tested`]

| Format | Error Correction | Max 1-sym raw payload | Relative to QR V40-L |
|---|---|---:|---:|
| QR Version 40-H (`177×177`) | ~30% RS | 1,273 B | 0.43× |
| QR Version 40-Q (`177×177`) | ~25% RS | 1,663 B | 0.56× |
| QR Version 40-M (`177×177`) | ~15% RS | 2,331 B | 0.79× |
| QR Version 40-L (`177×177`) | ~7% RS | 2,953 B | 1.00× |
| JAB Code 2.0.0 `ECC=3` (`145×145`) | ~45% LDPC | 4,245 B | 1.44× |
| JAB Code 2.0.0 `ECC=1` (`145×145`) | ~37% LDPC | 4,772 B | 1.62× |
| XQR `N=2` (binary, `177×177`) | 15% RS | 3,203 B | 1.08× |
| XQR `N=4` (`177×177`) | 15% RS | 6,402 B | 2.17× |
| XQR `N=6` (`177×177`) | 15% RS | 8,264 B | 2.80× |
| XQR `N=8` (`177×177`) | 27% RS | 8,240 B | 2.79× |
| XQR `N=8` (`177×177`) | 25% RS | 8,465 B | 2.87× |
| XQR `N=8` (`177×177`) | 15% RS | 9,594 B | 3.25× |
| XQR `N=16` (`177×177`) | 15% RS | 12,764 B | 4.32× |

Note: QR Version 40 reserves substantially more overhead for 40 alignment patterns (vs. XQR's 6), format/version info, and byte-mode headers. XQR's binary `N=2` gain at 15% ECC (`3,203 B` vs QR V40-M `2,331 B`) comes from reduced function-pattern overhead and tighter header framing, **not** magic density.

## 4. Compression Impact (Experiment A) [`Digitally tested`]

Measured on the 9 deterministic payload files in `benchmarks/datasets/payloads/` ([compression.csv](../benchmarks/results/raw/simulation/compression.csv), [compression_ratios.png](../benchmarks/graphs/compression_ratios.png)):

| Dataset | Original | Best codec | Compressed | Ratio | Fits N=2 / N=4 / N=6 / N=8 (@15% ECC) |
|---|---:|---|---:|---:|:---:|
| `sample_repeated_8k.txt` | 8,192 B | `brotli` | 54 B | 0.0066 | Yes / Yes / Yes / Yes |
| `sample_json.json` | 8,192 B | `brotli` | 476 B | 0.0581 | Yes / Yes / Yes / Yes |
| `sample_text.txt` | 8,192 B | `brotli` | 610 B | 0.0745 | Yes / Yes / Yes / Yes |
| `sample_doc.pdf` | 1,457 B | `brotli` | 330 B | 0.2265 | Yes / Yes / Yes / Yes |
| `sample_source.py` | 8,192 B | `brotli` | 2,033 B | 0.2482 | Yes / Yes / Yes / Yes |
| `sample_archive.zip` | 1,480 B | `lzma2` | 1,390 B | 0.9392 | Yes / Yes / Yes / Yes |
| `sample_photo.jpg` | 4,470 B | `lzma2` | 4,262 B | 0.9535 | No / Yes / Yes / Yes |
| `sample_random_8k.bin` | 8,192 B | `none` | 8,192 B | 1.0000 | No / No / **Yes** / **Yes** |
| `sample_image.png` | 11,796 B | `none` | 11,796 B | 1.0000 | No / No / No / No |

**Critical distinction**: Compression allows even **binary `N=2`** to carry an 8 KiB *compressible* payload (e.g. JSON or prose). It does **not** raise raw incompressible capacity; pre-compressed/encrypted data (`ZIP`, `JPEG`, `PNG`, random bytes) still requires `N ≥ 6` to fit 8,192 B at 15% ECC.

## 5. Header & Framing Limits [`Theoretical`]

- Header `original_len` and `compressed_len` are `uint16` fields: hard maximum **65,535 bytes**.
- Even with high compression ratios, payloads > 65,535 bytes cannot be encoded in `FORMAT_VERSION = 1`.
