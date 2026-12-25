# Shape & Hybrid Symbol Research (Experiments D & E)

> Labels: Clean scale sweeps are **`Digitally tested`**; degradation sweeps are **`Simulated`**. No physical or smartphone tests were performed.

## 1. Shape Alphabet & Vectorized Feature Extraction

Four equal-area (~0.36 cell area) antialiased black glyphs on white cells: `square`, `circle`, `triangle`, `diamond`.

During stabilisation we identified and fixed three bottlenecks:
1. **0.5 px finder-centre moment bias** in `detect.py`: shifted rectified cells off-centre, corrupting shape classification at `N=4, scale=12`.
2. **Slow contour loop**: replacing per-cell `cv2.findContours` (~6–10 s for 30,000 modules) with vectorized NumPy `extract_shape_features_batch()` reduced decode time to **~0.65–1.0 s** (~8–10× speedup).
3. **Translation invariance**: dropping raw centroid offsets (`cx_off, cy_off`) and using 18 invariant features (area ratio, extent, compactness `μ20+μ02`, aspect, top/bottom mass above/below centroid, bbox corner occupancy, `μ20`, `μ02`, axis-to-diagonal ray ratio, 8 centroid radial rays).

## 2. Shape Scale Sweep (Minimum Module Resolution) [`Digitally tested`]

Payload: 1,500 B random, `ECC 15%`, `compression="none"` ([shape.csv](../benchmarks/results/raw/simulation/shape.csv), [shape_hybrid_scale_degradation.png](../benchmarks/graphs/shape_hybrid_scale_degradation.png)):

| `N` | `scale=4` (740 px) | `scale=6` (1,110 px) | `scale=8` (1,480 px) | `scale=10` (1,850 px) | `scale=12` (2,220 px) | `scale=16` (2,960 px) |
|---:|---|---|---|---|---|---|
| 2 | PASS (`0.00033`) | PASS (`0.00027`) | PASS (`0.00000`) | PASS (`0.00000`) | PASS (`0.00000`) | PASS (`0.00000`) |
| 3 | FAIL (`0.05050`) | FAIL (`0.00312`) | PASS (`0.00017`) | PASS (`0.00000`) | PASS (`0.00000`) | PASS (`0.00000`) |
| 4 | FAIL (`0.08287`) | FAIL (`0.00166`) | PASS (`0.00017`) | PASS (`0.00000`) | PASS (`0.00000`) | PASS (`0.00000`) |

**Key finding**: Shapes (`N ≥ 3`) **fail at `scale ≤ 6`** because glyphs are only ~2.4–4 px wide and aliasing collapses geometric cues. Reliable zero-error decoding requires **`scale ≥ 10–12` px/module** (symbol image ≥ `1,850–2,220` px wide).

## 3. Shape Degradation Sweep (`scale=12`) [`Simulated`]

| Condition | `N=3` (`ok`, `SER`) | `N=4` (`ok`, `SER`) |
|---|---|---|
| `gaussian_blur(0.5)` | PASS (`0.0000`) | PASS (`0.0000`) |
| `gaussian_blur(1.0)` | PASS (`0.0000`) | PASS (`0.0001`) |
| `gaussian_blur(1.5)` | FAIL (`0.0593`) | FAIL (`0.0324`) |
| `gaussian_noise(4.0 / 8.0 / 14.0)` | PASS (`0.0000`) | PASS (`0.0000`) |
| `jpeg_420(85 / 65 / 45)` | PASS (`0.0000`) | PASS (`0.0000`) |
| `camera_mild` | PASS (`0.0006`) | FAIL (`0.0134`) |
| `camera_moderate` | FAIL (`0.0122`) | PASS (`0.0026`) |

Shapes are remarkably immune to additive noise and JPEG 4:2:0 compression (binary contour thresholding ignores chroma and gentle ringing), **but** sensitive to blur (`σ ≥ 1.5`) and perspective resampling distortion. Note that `shape N=4` carries at most `7,532 B` raw (`6,402 B` @15% ECC) — **it cannot hit 8 KiB incompressible on its own**.

## 4. Hybrid Mode: Shape × 2 Foreground Tones (Experiment E)

To test whether combining geometry and intensity reaches 8 KiB, we implemented `KIND_HYBRID` (`kind_id = 4`):
- `states ∈ {4, 6, 8}` = `{2, 3, 4}` shapes × `2` foreground tones (`(0,0,0)` black and `(128,128,128)` mid-grey on white).
- Decoder decouples calibration: pools both tones per shape for robust centroids, and estimates tone threshold via local foreground ratio `p15 / max(p90, 20)`.

Results ([hybrid.csv](../benchmarks/results/raw/simulation/hybrid.csv), 2,048 B random, `ECC 15%`):

| Condition | `hybrid N=4` | `hybrid N=6` | `hybrid N=8` |
|---|---|---|---|
| `clean scale=8` | PASS (`0.0000`) | PASS (`0.0002`) | FAIL (`0.0061`) |
| `clean scale=12` | PASS (`0.0000`) | PASS (`0.0000`) | PASS (`0.0000`) |
| `gaussian_blur(0.5)` | PASS (`0.0000`) | FAIL (`0.0022`) | FAIL (`0.0017`) |
| `gaussian_blur(1.0)` | PASS (`0.0005`) | PASS (`0.0012`) | FAIL (`0.0027`) |
| `gaussian_noise(4.0 / 8.0)` | PASS (`0.0000`) | PASS (`≤0.0002`) | PASS (`≤0.00003`) |
| `jpeg_420(85 / 65)` | PASS (`0.0000`) | PASS (`≤0.00013`) | PASS (`≤0.00076`) |
| `camera_mild` | PASS (`0.0005`) | FAIL (`0.0024`) | PASS (`0.0035`) |
| `camera_moderate` | PASS (`0.0009`) | FAIL (`0.0060`) | FAIL (`0.0033`) |

In the 8 KiB incompressible stress test (`scale=12`), both `hybrid N=6 @15%` and `hybrid N=8 @15%` passed `clean`, `jpeg_420 q=75`, `noise σ=8`, and `camera_mild`, **but failed both `camera_moderate` and `camera_severe`**.

## 5. Practical Verdict on Shapes & Hybrid

- **Impractical for compact smartphone scanning**: requiring `10–12+` px/module demands ~**2,000+ px across the symbol alone** in the camera sensor (a large fraction of a 12 MP frame focused tightly at short range with near-zero motion blur).
- Pure **colour** (`N=6..8`) or **grayscale** (`N=6`) achieve equal or higher capacity with far smaller module resolution requirements and markedly better robustness under blur and perspective in simulation.
