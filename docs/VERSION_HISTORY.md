# Version History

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
- Fixed RS erasure miscorrection bug (`completed.md` §5.3): switched `_decode_rs_blocks` to ascending erasure schedule (`0` erasures first), capped erasures at `P_i - 2`, disabled default erasures for shape/hybrid, and added CRC-guarded pure-error retry.
- Removed unused `close_rectified()` helper from `decoder/header.py`.
- Fixed `DecodeResult.to_dict()` JSON serialization of `header.raw` bytes (now hex string) and `kind_id` population when `check_header=False`.
- Updated `FORMAT_VERSION = 1` kind table to register `4 = hybrid` while keeping ids `0..3` unchanged and backwards-compatible.
