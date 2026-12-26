# Version History

## 0.9.3 — JAB Code 2.0.0 Baseline, 5-Device Ablation & Archived Paper (2026-12-26, branch `research/xqr-feasibility`)

Format version unchanged (`FORMAT_VERSION = 1`). No changes to codec behaviour; adds standardized baseline evaluation, full cross-device ablation, compiled paper, and permanent Zenodo DOIs.

### Added
- **Official JAB Code 2.0.0 benchmark (`scripts/run_jabcode_benchmark.py`)**: compiled Fraunhofer SIT's reference implementation (ISO/IEC 23634) from source; measured exact 1-symbol capacity ceiling (`4,772 B` at `ECC=1`, `4,245 B` at `ECC=3` in `145×145`) and ran 987 `Simulated` head-to-head trials (`scale=6`, `n=20` seeds/condition).
- **Full 5-device blind decoder ablation (`scripts/run_5device_ablation.py`)**: evaluated unmodified Git snapshots of `v0.9.0` (`b0a65d1`), `v0.9.1` (`23caa7a`), and `v0.9.2` (`bd1ee19`) across all 199 real XQR photos (`597` CIELAB runs): **`18/199 (9.0%) → 61/199 (30.7%) → 110/199 (55.3%)`** overall; target 8 KiB `color_n8_print` @ 25–27% ECC: **`14/50 (28.0%) → 23/50 (46.0%) → 46/50 (92.0%)`** (unseen Samsung devices: **`0/22 → 0/22 → 19/22 = 86.4%`**).
- **Research paper & archival DOIs**: published root-level 11-page [`xqr_paper.pdf`](../xqr_paper.pdf) (Zenodo preprint DOI: [`10.5281/zenodo.25656053`](https://doi.org/10.5281/zenodo.25656053); software archive DOI: [`10.5281/zenodo.25655829`](https://doi.org/10.5281/zenodo.25655829)).
- **Documentation overhaul**: rewrote `README.md` with embedded charts and BibTeX, refreshed `research/*.md`, `docs/*.md`, `benchmarks/results/README.md`, `experiments/README.md`, and `terms.md`, and removed `benchmarks/SMARTPHONE_TEST_GUIDE.md`.

## 0.9.2 — Cross-Brand Sobel Edge-Energy Local Lattice Snapping (2026-12-26, branch `research/xqr-feasibility`)

Format version unchanged (`FORMAT_VERSION = 1`). All improvements are 100% blind (zero ground truth used).

### Changed
- **Sobel edge-energy local lattice snapping** (`decoder/rectify.py`, `sample_with_edge_snap`): evaluates separable gradient-energy minima across an `11×11` tile lattice with parabolic sub-pixel refinement, anchored per tile to the 9-point finder+alignment quadratic prior to prevent integer-module wrap slip. Removes arbitrary lens barrel/pincushion distortion, screen bowing, and perspective residual across diverse smartphone optics and ISPs.
- **Batch photo decoder** (`scripts/decode_capture_runs.py`): decodes standalone friend-contributed capture folders containing `metadata.txt` + `payload_hex` + original JPEGs.
- **Unified 5-device reporting** (`scripts/plot_smartphone_results.py`, `scripts/build_combined_results.py`): aggregates **217 real photos across 5 phones (3 brands, Android 11/15/16/17)**.

### Verified Impact (`Smartphone tested`, screen capture, `v0.9.2` blind decoder)
- **Xiaomi `2404ARN45A` (`N=8` 8 KiB, 20 shots)**: `v0.9.0` `2/20 (10%)` → `v0.9.1` `18/20 (90%)` → **`v0.9.2` `20/20 (100%)` in both LAB and RGB**.
- **Xiaomi `23053RN02A` (`print` `N=6/7/8`, 20 shots)**: **`20/20 (100%)` with `SER = 0.0000` (zero errors)**.
- **5-device pooled `color_n8_print_e25_8k` + `e27_8k` (`8,192 B` raw)**: **`46/50 (92.0%)` in LAB** (`25/27` + `21/23`).
- **XQR finder detection**: **`198/199 (99.5%)`** across all 5 devices (vs baseline `qr_v40_l` via `zbarimg`: `5/18 = 27.8%`).

## 0.9.1 — Real Smartphone Geometry & Calibration Hardening (2026-12-20, branch `research/xqr-feasibility`)

Format version unchanged (`FORMAT_VERSION = 1`). All improvements are 100% blind (zero ground truth used).

### Changed
- **9-point quadratic residual warp + tight 3×3 centre sampling** (`decoder/rectify.py`, `sample_with_polywarp`): fits a 6-parameter quadratic displacement field `(dx, dy)` from the 3 finder centres + up to 6 alignment patterns inside the rectified canvas to remove mild lens barrel distortion and LCD/Bayer neighbour bleed.
- **Unsupervised core-margin centroid refinement** (`decoder/pipeline.py`, colour `N ≥ 3`): 3-iteration high-margin median EM initialized from the calibration strip, correcting drift between the 8-sample upper-left calibration strip and the ~30k data modules.
- **Fast async smartphone harness** (`scripts/run_smartphone_bench.py`): `ls -1t | head` polling, background decode thread pool, dual LAB+RGB logging, auto-unique per-device filenames, plus `scripts/rescore_smartphone.py` for honest ablation comparisons.

### Verified Impact (`Smartphone tested`, Xiaomi `2404ARN45A`, screen capture, raw 8,192 B `N=8`)
- `v0.9.0` (LAB): `4 / 25` (`16.0%`)
- `v0.9.1` (LAB): **`22 / 25` (`88.0%`)** — `color_n8_maxsep` hit **`10 / 10 (100%)`** in the 8k run
- `v0.9.1` (RGB): **`23 / 25` (`92.0%`)** — `color_n8_print` hit **`13 / 13 (100%)`** across both runs (`quick` + `8k`)

## 0.9.0 — Research Prototype (2026-12-19, branch `research/xqr-feasibility`)

Format version: **`1`** (`FORMAT_VERSION = 1`).

### Added
- **Traditional QR baseline** (`research/TRADITIONAL_QR.md`, `scripts/qr_capacity_table.py`, `benchmarks/datasets/qr_capacity_table.json`): exact V1–V40 table verified with `segno` (`boost_error=False`).
- **Core coding stack**: GF(256) (`0x11D`, `α=2`), systematic Reed–Solomon encoder and Berlekamp–Massey/Forney errors-and-erasures decoder, exact block packing `(k, b)` with `b = floor(log2(N^k))`, 177×177 conflict-checked layout, 16-byte CRC-16/CCITT-FALSE header repeated 4×.
- **Compression codecs**: `none`, `deflate` (zlib level 9), `zstd` (level 3), `brotli` (quality 6), `lzma2` (raw filter preset 6), plus `auto` selector.
- **Symbol modalities**: `binary` (id 0), `grayscale` (id 1), `color` (id 2, `print` and `maxsep` palette families), `shape` (id 3, 2–4 equal-area glyphs), and **`hybrid`** (id 4, 2–4 shapes × 2 foreground tones = 4/6/8 states).
- **Decoder pipeline**: multi-threshold finder detection, **+0.5 px moment edge correction**, **6-point alignment-pattern NCC homography refinement**, multi-threshold header decode, quadratic white/black surface calibration with MAD clipping, LAB/RGB/gray nearest-centroid classifier, **vectorized 18-D translation-invariant shape feature extractor**, decoupled hybrid calibration, hardened ascending erasure-guided RS decoding with CRC-guarded retry.
- **Simulation module** (`src/xqr/simulation/degrade.py`): seeded camera degradations explicitly labelled `Simulated`.
- **CLI** (`python -m xqr.cli`): `encode`, `decode`, `info`, `capacity`, `version`.
- **Test suite**: 151 pytest unit, round-trip, integration, and simulated-degradation tests.
- **Benchmarks, datasets, charts, docs, examples**: reproducible scripts and full research documentation.

### Notable fixes during stabilisation
- Fixed `0.5 px` finder-centre moment bias in `decoder/detect.py` that shifted rectified cells off-centre for shape decoding.
- Added alignment-pattern homography refinement in `decoder/detect.py` to fix ~40 px bottom-right corner error under perspective warp.
- Replaced slow per-cell `cv2.findContours` loop (~6–10 s) with vectorized numpy moment/occupancy/ray feature extraction (~0.3–0.4 s) and removed raw centroid-offset features for translation invariance.
- Fixed RS erasure miscorrection bug: switched `_decode_rs_blocks` to ascending erasure schedule (`0` erasures first), capped erasures at `P_i - 2`, disabled default erasures for shape/hybrid, and added CRC-guarded pure-error retry.
- Removed unused `close_rectified()` helper from `decoder/header.py`.
- Fixed `DecodeResult.to_dict()` JSON serialization of `header.raw` bytes (now hex string) and `kind_id` population when `check_header=False`.
- Updated `FORMAT_VERSION = 1` kind table to register `4 = hybrid` while keeping ids `0..3` unchanged and backwards-compatible.
