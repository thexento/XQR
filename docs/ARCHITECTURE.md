# XQR Architecture

This document describes the module layout, data flow, and extension points of the XQR experimental 177 × 177 2D symbol research codebase.

## Package layout

```
src/xqr/
├── constants.py              # Grid geometry, header offsets, kind/codec IDs, ECC limits
├── layout.py                 # Deterministic 177x177 GridLayout builder (conflict-checked)
├── capacity.py               # Exact block-packing capacity, RS block split, interleaving
├── cli.py                    # CLI: encode, decode, info, capacity, version
├── compression/
│   └── codecs.py             # none, deflate, zstd, brotli, lzma2 + auto selector
├── error_correction/
│   ├── gf256.py              # GF(256) field (prim poly 0x11D, alpha=2) + poly helpers
│   └── reedsolomon.py        # Systematic RS encoder & errors+erasures BM/Forney decoder
├── symbols/
│   ├── mapping.py            # Block coding (k, b) with b = floor(log2(N^k))
│   ├── palettes.py           # Grayscale ramp + print/maxsep CIELAB colour palettes
│   └── shapes.py             # 4 equal-area glyphs + vectorized 20-D feature extractor
├── encoder/
│   ├── framing.py            # 16-byte binary header, CRC-16/CCITT-FALSE, majority decode
│   └── grid.py               # encode_payload() -> EncodedSymbol (RGB PNG)
├── calibration/
│   └── surface.py            # Robust quadratic RGB white/black illumination surfaces
├── decoder/
│   ├── detect.py             # Finder-contour detection + alignment-pattern homography refinement
│   ├── rectify.py            # Perspective warp, 9-pt polywarp & blind Sobel edge-snap lattice sampling
│   ├── header.py             # Multi-threshold 4-row header extraction
│   ├── classify.py           # LAB/RGB/gray nearest-centroid & margin confidence
│   └── pipeline.py           # decode_image() + unsupervised core-margin colour EM -> DecodeResult
└── simulation/
    └── degrade.py            # Seeded camera degradation transforms (always 'Simulated')
```

## End-to-end data flow

```
ENCODING
  payload (bytes, <= 65,535 B)
     │
     ▼
  compression (none / deflate / zstd / brotli / lzma2 / auto)
     │
     ▼
  header framing (16 B: "XQ" + version/kind + states + ecc + codec + lens + CRCs)
     │                                 │
     ▼                                 │ (4x repeated rows, 128 modules each)
  zero-pad to D bytes                  │
     │                                 │
     ▼                                 │
  split into B blocks (D_i <= 120)     │
  RS encode each block (P_i parity)    │
  interleave: data[0..], parity[0..]   │
     │                                 │
     ▼                                 │
  block symbol packing (k, b)          │
  N-state symbols -> row-major grid ◄──┘
     │
     ▼
  render RGB image (+ finders, separators, timing, alignment, cal strip, quiet zone)
```

```
DECODING
  input RGB image (or PNG path)
     │
     ▼
  locate_grid(): multi-threshold finder contours -> parallelogram BR ->
                 6-point alignment NCC template refinement -> outer corners
     │
     ▼
  rectify_and_sample(): homography warp to canonical canvas (module_px=10)
     │
     ▼
  read_header_from_rgb(): global/per-row midpoint, Otsu, fixed ->
                          majority vote / individual row fallback (CRC-checked)
     │
     ├── if kind in {shape, hybrid}: re-rectify at shape_module_px=12
     │
     ▼
  calibration & classification
     ├── binary/grayscale/color: blind Sobel edge-energy local lattice snapping
     │   (anchored to 9-pt alignment prior; falls back to polywarp) ->
     │   tight 3x3 centre sample -> quadratic white/black surface normalisation ->
     │   calibration-strip median centroids -> nearest centroid (LAB/RGB/gray) ->
     │   (colour N>=3) 3-iteration unsupervised core-margin median EM
     ├── shape: vectorized 18-D translation-invariant geometric features ->
     │   median centroids scaled by within-state std
     └── hybrid: decoupled shape centroids (pooled across tones) +
                 local foreground tone ratio p15/max(p90,20)
     │
     ▼
  unpack_bytes() -> block/byte confidence mapping
     │
     ▼
  _decode_rs_blocks(): ascending erasure schedule (0 erasures FIRST, capped
                       at P_i - 2) -> deinterleave -> RS decode
     │
     ▼
  decompress(expected_len) + CRC-16 check
     └── if failed AND erasures were used: retry pure-error RS decode (0 erasures)
```

## Extension points

- **New compression codec**: assign a new ID in `constants.py` (`COMPRESSION_NAMES`), implement compress/decompress in `compression/codecs.py`.
- **New symbol kind**: assign a new nibble ID in `KIND_NAMES` (0–15), handle validation/rendering in `encoder/grid.py` and calibration/classification in `decoder/pipeline.py`, bump `FORMAT_VERSION` if incompatible.
- **New colour palette family**: add table to `symbols/palettes.py` and select via `--color-family`.
- **Alternative erasure / soft-decoding policies**: tune `erasure_threshold` or replace `_decode_rs_blocks()` in `decoder/pipeline.py`.

## Design invariants

1. `GRID_SIZE` is fixed at `177` (matching QR Version 40) for direct apples-to-apples comparison.
2. No fractional bits per symbol are claimed; packing strictly uses `b = floor(log2(N^k))`.
3. `RS_MAX_CODEWORD = 255` and `MAX_DATA_BLOCK = 120` ensure every block fits comfortably inside GF(256).
4. Optional `truth` passed to `decode_image()` is strictly diagnostic (symbol error rate) and never influences decoding decisions.
5. Synthetic degradations live under `xqr.simulation` and must always be labelled `Simulated`.
