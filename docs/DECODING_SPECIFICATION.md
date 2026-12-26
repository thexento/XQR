# XQR Decoding Specification (Format Version 1)

> Status: Experimental research specification (`FORMAT_VERSION = 1`, release `v0.9.3`).

## 1. Grid Detection & Alignment Refinement (`decoder/detect.py`)

1. Convert input to grayscale (downscale longest side to ≤ 1,800 px for contour speed; coordinates are mapped back to original resolution).
2. Run contour tree extraction (`cv2.RETR_TREE`) over five binary-inverted thresholds: Otsu, adaptive Gaussian (block sizes 31, 61, 101), and fixed 127.
3. Accept nested contours with outer area ≥ 12 px², child/outer area ratio in `[0.20, 0.88]`, grandchild/outer ratio in `[0.06, 0.62]`, and `minAreaRect` aspect ≥ `0.42`.
4. Add `+0.5` to OpenCV pixel-index moments `(m10/m00, m01/m00)` so finder centres lie on exact outer pixel-edge coordinates matching `[c, c+1] × [r, r+1]`.
5. Deduplicate overlapping candidates across thresholds, select the best right-isosceles-like triplet (area, size similarity, aspect, orthogonality), and order as `(TL, TR, BL)`.
6. Estimate the BR finder centre by parallelogram completion and project outer grid corners `(0,0), (177,0), (177,177), (0,177)`.
7. **Alignment-pattern refinement**: warp grayscale to a coarse `4 px/module` canvas (24-module margin), run zero-mean normalized cross-correlation (`cv2.TM_CCOEFF_NORMED`) against a 5×5 alignment template around all 6 alignment centres (accepting peaks ≥ `0.55`, with wider search near `(170, 170)`). Solve a multi-point homography (`cv2.findHomography`) over the 3 finder centres + detected alignment centres to recover accurate outer corners under perspective warp.
8. Fallback for clean axis-aligned images without detectable finder triplets: bounding box of non-white pixels (`gray < 245`), tagged `bbox-fallback`.

## 2. Perspective Rectification & Sampling (`decoder/rectify.py`)

- Warp outer grid corners to a canonical canvas of `(177 + 2 * 4) * module_px` pixels using bilinear interpolation (`INTER_LINEAR`) and `BORDER_REPLICATE`.
- Default `module_px = 10`; for `shape` and `hybrid` kinds, re-rectify at `shape_module_px = 12`.
- **Blind Sobel edge-energy local lattice snapping (`v0.9.2`, `sample_with_edge_snap`)**: for non-shape modes, computes separable Sobel gradient magnitudes `|Ix|`, `|Iy|`, searches local periodic minima across an `11 × 11` tile lattice with parabolic sub-pixel refinement, unwraps integer-module phase per tile against the 9-point finder+alignment quadratic prior, bilinearly upsamples `(dx, dy)` to `177 × 177`, and samples a tight `3 × 3` centre patch (falling back to `sample_with_polywarp` when edge contrast confidence `< 0.08`).
- Quiet-zone white samples are collected from a sparse ring at offsets `-1, -2, -3` modules outside the grid.

## 3. Header Extraction (`decoder/header.py`)

Read mean luminance at the 4 × 128 state-independent header coordinates (rows 9–12, cols 8–135). Try thresholds in order:
1. Global 10th–90th percentile midpoint
2. Per-row 15th–85th percentile midpoint
3. Global 1-D Otsu
4. Fixed thresholds `100`, `127`, `155`
5. Per-row 1-D Otsu

For each threshold attempt, run `decode_header_rows()`:
- First try bitwise **majority vote** across the 4 rows (`source = 0`), checking magic `b"XQ"`, version, kind, states, ECC, codec ID, and CRC-16 over bytes `0..13`.
- If majority fails CRC, try each row individually in order `1..4`.

## 4. Calibration & Classification

### 4.1 Binary, Grayscale, Colour (`calibration/surface.py`, `decoder/classify.py`)

1. Collect all known white (`0`) and black (`1`) reference samples: finders, separators, timing, alignment, all 4 decoded header rows, and quiet-zone samples.
2. Fit separate quadratic RGB surfaces `c0 + c1*x + c2*y + c3*x^2 + c4*x*y + c5*y^2` per channel using 4-iteration MAD sigma clipping (`_robust_fit`).
3. Normalise every module: `norm = (rgb - black_surface) / max(white_surface - black_surface, 8.0)`.
4. Map normalised RGB to feature space:
   - `binary` / `grayscale`: mean luminance (`1-D`).
   - `color`: CIELAB (`color_space="lab"`, default) or normalised RGB (`"rgb"`).
5. Compute per-state **median** centroid from the 8 calibration cells per state (2 rows × 4 repeats).
6. **Unsupervised core-margin colour EM (`v0.9.1+`, `color` with `N ≥ 3`)**: runs 3 iterations updating each state centroid to the median of high-margin core data modules (`d2 - d1 > 8.0` in LAB or `0.08` in RGB, requiring `≥ 100` samples/state) without using any ground truth.
7. Nearest-centroid classification returns `(state, margin = d2 - d1, confidence = margin / state_spacing)`.

### 4.2 Shape (`symbols/shapes.py`, `decoder/pipeline.py`)

1. Extract vectorized **translation-invariant** geometric features (`extract_shape_features_batch`) for all calibration cells and all data cells:
   - 18 selected features: `area_ratio`, `extent`, `compactness` (`μ20 + μ02`), `aspect`, `top_half` (above centroid), `bottom_half` (below centroid), `corner_ratio` (shape bbox corners), `μ20`, `μ02`, `axis_diag_ratio`, and 8 radial ray distances from centroid.
   - Raw centroid offsets `(cx_off, cy_off)` are excluded so sub-pixel rectification shifts do not break shape classification.
2. Scale features by `max(median within-state std, 0.02)` and classify by nearest scaled centroid.

### 4.3 Hybrid (`shape × 2 tones`)

1. Decouple shape and tone calibration:
   - Pool both foreground tones per shape (16 samples/shape) to fit robust shape centroids.
   - Pool all shapes per tone (`n_shapes × 8` samples/tone) to estimate foreground darkness ratio `p15 / max(p90, 20)`.
2. Classify `shape_idx` (nearest shape centroid) and `tone_idx` (threshold at midpoint between the two tone medians), combining as `state = shape_idx * 2 + tone_idx`.

## 5. Unpacking, Reed–Solomon Decoding & Erasure Safety

1. Compute packing `(k, b)` from `(header.states, layout.n_data)` and unpack `T` stream bytes.
2. Map per-symbol confidence to symbol-block confidence (`min` over `k` symbols; `0.0` if decoded integer `≥ 2^b`) and to byte confidence (`min` over overlapping symbol blocks).
3. **Hardened erasure policy (`_decode_rs_blocks`)**:
   - **Ascending order**: try `0` erasures first, then `⌊n_low/4⌋`, `⌊n_low/2⌋`, `⌊3 n_low/4⌋`, `n_low`. Trying pure error correction first prevents miscalibrated confidence maps from inducing RS miscorrection.
   - **Safety cap**: never erase more than `max(0, P_i - 2)` bytes in any block so at least 2 parity symbols always remain for syndrome validation.
   - **Shape & hybrid default**: confidence-based erasures are disabled by default (`effective_erasure = 0.0`) because scaled geometric margins are not calibrated erasure probabilities.
   - **CRC-guarded retry**: if decompression or CRC-16 fails after an erasure-assisted RS decode reported success, the decoder automatically retries pure-error RS decoding (`0` erasures) before reporting failure.

## 6. Decompression & Integrity Verification

1. Slice `decoded_data[:header.compressed_len]`.
2. Decompress using `header.compression` and verify length equals `header.original_len`.
3. Compute `crc16_ccitt(payload)` and verify equality with `header.payload_crc16`.
4. Return `DecodeResult` with `success=True` only if every check passes; otherwise `success=False`, `payload=None`, and explicit `error` message.

## 7. Known Failure Modes

- **Severe blur or downscaling**: destroys finder contours or merges adjacent grayscale/colour states beyond ECC radius.
- **Tiny shape modules (< 8 px/module)**: aliasing collapses contour/moment geometry between squares, circles, triangles, and diamonds.
- **Extreme colour cast / complete desaturation**: collapses chroma states in CIELAB (`a*`, `b*` → 0).
- **Heavy JPEG 4:2:0 compression**: blurs chroma channels (`Cb`/`Cr`), severely affecting colour modes at low quality (< 55–75 depending on `N`).
- **Local shadows / specular glare**: violates the smooth quadratic illumination model if high-frequency lighting variation occurs inside the grid.
