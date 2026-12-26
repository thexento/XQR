# XQR

[![Paper DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25656053.svg)](https://doi.org/10.5281/zenodo.25656053)
[![Code DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25655829.svg)](https://doi.org/10.5281/zenodo.25655829)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab.svg)](pyproject.toml)

An experimental research implementation testing whether **8 KiB (8,192 B) of incompressible binary payload** can be reliably recovered from a single **177 × 177** QR-sized multi-state symbol captured by a smartphone camera.

Traditional QR Code Version 40 (`177 × 177` modules) holds at most **2,953 B** in byte mode at EC level L (`2,331 B` M, `1,663 B` Q, `1,273 B` H; verified with `segno`, `boost_error=False`). XQR keeps the grid fixed at `177 × 177` and evaluates grayscale, colour, geometric shape, and shape × tone hybrid alphabets with exact block coding, GF(256) Reed–Solomon error correction, and a blind computer-vision decoder.

**[Read the 11-page paper (`xqr_paper.pdf`)](xqr_paper.pdf)** · [Consolidated Results](benchmarks/results/README.md) · [Metrics Glossary](terms.md) · [Feasibility Report](research/FEASIBILITY_REPORT.md)

> XQR is a research prototype, not a production standard, and is not compatible with standard QR scanners.

---

## Key Findings

| Finding | Evidence Tier | Result |
|---|---|---|
| Minimum states for 8 KiB raw payload | `Theoretical` | **N ≥ 6** required (`N=8 @ 25% ECC`: **8,465 B**; `@ 27%`: **8,240 B**) |
| Single-symbol JAB Code 2.0.0 ceiling | `Digitally tested` | `145 × 145` caps at **4,772 B** (`ECC=1`) / **4,245 B** (`ECC=3`); 8 KiB needs 2 docked symbols |
| JAB Code 2.0.0 vs. XQR `v0.9.2` (`scale=6`) | `Simulated` | XQR `N=8` (8 KiB): **20/20** across 6 conditions, **18/20 (90%)** `camera_severe` vs. **0/20** JAB Code 1-sym & 2-sym |
| Finder detection (5 Android phones, 217 photos) | `Smartphone tested` | XQR: **198/199 (99.5%)** vs. QR V40-L (`zbarimg`): **5/18 (27.8%)** (`binary_n2_e15`: **14/17 = 82.4%**) |
| Target 8 KiB (`color_n8_print`, 25–27% ECC) | `Smartphone tested` | **46/50 (92.0%)**, Wilson 95% CI `[81.2%, 96.9%]` (`e25`: `25/27`, `e27`: `21/23`) |
| Blind decoder ablation (`v0.9.0 → v0.9.1 → v0.9.2`) | `Smartphone tested` | All 199 XQR photos: **9.0% → 30.7% → 55.3%**; target 8 KiB: **28.0% → 46.0% → 92.0%** |
| Cross-brand palette portability (`maxsep` vs. `print`) | `Smartphone tested` | `maxsep`: **23/23 (100%)** on Xiaomi + realme, **1/22 (4.5%)** on Samsung ISPs |
| Grayscale on LCD screen (`N=4, 6`) | `Smartphone tested` | `gray_n4_e15`: **2/16 (12.5%)**; `gray_n6_e15_8k`: **0/16 (0.0%)** (display gamma compression) |
| Compressible 8 KiB (`sample_json.json`) | `Digitally tested` | `brotli` shrinks to **476 B (5.8%)**, fitting comfortably in binary `N=2 @ 15% ECC` |
| Printed paper / iOS / phone JAB Code | Untested | Not performed; see [Limitations](#limitations--evidence-tiers) |

**Practical recommendation (Android screen-to-camera, incompressible 8 KiB):** `color`, `N=8`, `print` palette, **25–27% RS ECC**, decoded in **CIELAB** using `v0.9.2` blind Sobel edge-energy local lattice snapping.

---

## Real Smartphone Evaluation (5 Devices, 217 Photos)

All real captures (`capture_medium=screen`) were photographed from a laptop LCD indoors across five Android devices spanning three manufacturers and Android 11–17: **Xiaomi `2404ARN45A`** (15), **Xiaomi `23053RN02A`** (15), **realme `RMX3990`** (16), **Samsung `SM-A105F`** (11), and **Samsung `SM-A556E`** (17).

![Real smartphone screen-capture pass-rate matrix across five Android devices](benchmarks/graphs/smartphone_five_device_8k.png)

### Cross-Device Blind Decoder Ablation

Evaluated on unmodified Git snapshots — `v0.9.0` (`b0a65d1`, fixed box average), `v0.9.1` (`23caa7a`, 9-point quadratic residual warp + core-margin colour EM), and `v0.9.2` (`bd1ee19`, blind Sobel edge-energy local lattice snapping anchored to the 9-point prior) — across all 199 real XQR photographs in CIELAB. On the two Samsung phones (never seen during decoder tuning), target 8 KiB `color_n8_print` recovery jumped from **0/22 (0.0%)** to **19/22 (86.4%)**.

![5-device blind decoder ablation from v0.9.0 to v0.9.2](benchmarks/graphs/ablation_5devices.png)

---

## Baseline Comparison: JAB Code 2.0.0 (ISO/IEC 23634)

Fraunhofer SIT's official reference implementation (`jabcodeWriter` / `jabcodeReader` v2.0.0) was compiled from source and benchmarked against XQR `v0.9.2` across **987 `Simulated` trials** (`scale=6` px/mod, `n=20` seeds/condition) using identical degradations from [`src/xqr/simulation/degrade.py`](src/xqr/simulation/degrade.py). JAB Code uses stronger LDPC parity (37–45% at `ECC=1..3`), but its `145 × 145` single-symbol limit forces two docked symbols for 8 KiB, increasing sensitivity to perspective warp.

![JAB Code 2.0.0 vs XQR v0.9.2 capacity and simulated recovery rates](benchmarks/graphs/jabcode_vs_xqr.png)

---

## Theoretical Capacity (`177 × 177`)

XQR reserves **1,166** fixed binary modules (3 finders, separators, timing tracks, 6 alignment patterns, and a 4 × 128-bit redundant header) plus `8N` calibration modules, leaving `M(N) = 30,163 - 8N` data modules packed strictly with exact block coding `b = floor(log2(N^k))`.

| `N` | `M(N)` | `(k, b)` | Bits/sym | Raw `T` (B) | Data @ 15% ECC | Data @ 25% ECC | Fits 8 KiB @ 15%? |
|---:|---:|---|---:|---:|---:|---:|:---:|
| 2 | 30,147 | `(1, 1)` | 1.0000 | 3,768 | 3,203 | 2,826 | No |
| 3 | 30,139 | `(12, 19)` | 1.5833 | 5,963 | 5,069 | 4,472 | No |
| 4 | 30,131 | `(1, 2)` | 2.0000 | 7,532 | 6,402 | 5,649 | No |
| 5 | 30,123 | `(28, 65)` | 2.3214 | 8,734 | 7,424 | 6,550 | No |
| 6 | 30,115 | `(12, 31)` | 2.5833 | 9,722 | **8,264** | 7,291 | Yes |
| 7 | 30,107 | `(31, 87)` | 2.8065 | 10,559 | 8,975 | 7,919 | Yes |
| 8 | 30,099 | `(1, 3)` | 3.0000 | 11,287 | **9,594** | **8,465** | Yes |
| 16 | 30,035 | `(1, 4)` | 4.0000 | 15,017 | 12,764 | 11,263 | Yes |

![Comparison of QR Code Version 40 and XQR theoretical capacities](benchmarks/graphs/xqr_vs_qr_capacity.png)

---

## Quick Start

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Encode, inspect, and decode a raw 8 KiB payload:

```bash
PYTHONPATH=src .venv/bin/python -m xqr.cli capacity --ecc-pct 25
PYTHONPATH=src .venv/bin/python -m xqr.cli encode benchmarks/datasets/payloads/sample_random_8k.bin \
  -o /tmp/xqr.png --kind color --states 8 --ecc-pct 25 --scale 6
PYTHONPATH=src .venv/bin/python -m xqr.cli info /tmp/xqr.png
PYTHONPATH=src .venv/bin/python -m xqr.cli decode /tmp/xqr.png -o /tmp/recovered.bin
```

Run tests and reproduce benchmarks:

```bash
.venv/bin/python -m pytest
.venv/bin/python scripts/generate_datasets.py
.venv/bin/python scripts/run_benchmarks.py
.venv/bin/python scripts/run_multiseed_benchmarks.py
.venv/bin/python scripts/run_5device_ablation.py
.venv/bin/python scripts/run_smartphone_bench.py --help
```

To run the JAB Code 2.0.0 comparison, build Fraunhofer SIT's `jabcodeWriter` and `jabcodeReader` and pass their paths to `scripts/run_jabcode_benchmark.py --jab-writer <path> --jab-reader <path>`.

---

## Sample Symbols

Example outputs rendered at 85–100% payload capacity live in [`examples/`](examples/README.md):

| `color N=8 print` (8 KiB) | `grayscale N=4` | `shape N=4` | `hybrid N=8` |
|:---:|:---:|:---:|:---:|
| ![Color N=8 print](examples/xqr_color_n8_print.png) | ![Grayscale N=4](examples/xqr_grayscale_n4.png) | ![Shape N=4](examples/xqr_shape_n4.png) | ![Hybrid N=8](examples/xqr_hybrid_n8.png) |

---

## Limitations & Evidence Tiers

Every claim in this repository and paper uses one of five strict labels:

| Label | Meaning |
|---|---|
| `Theoretical` | Derived from exact grid geometry, coding bounds, or CIELAB metrics |
| `Digitally tested` | Lossless software encode → decode round-trip |
| `Simulated` | Seeded software degradations (blur, motion blur, noise, JPEG 4:2:0, Bayer CFA, approx CMYK, perspective warp) |
| `Smartphone tested` | Real Android smartphone camera photographs of a laptop LCD (`capture_medium=screen`) |
| `Physically tested` | Printed on paper and photographed *(none performed)* |

Explicit limitations:
- **No printed-paper (`Physically tested`) tests** — ink/CMYK gamut compression, dot gain, glare, and paper curl remain unevaluated.
- **Android LCD captures only** — iOS cameras, OLED PWM-dimmed displays, outdoor glare, and extreme oblique angles (>30°) were not tested.
- **No real-smartphone JAB Code captures** — JAB Code 2.0.0 was evaluated under `Digitally tested` and `Simulated` conditions only.
- **Sample size & latency** — pooled per-config phone counts (`n = 23–27`) carry ~±10–18% Wilson 95% CIs; decoding runs off-device in Python (~0.5–1.0 s/image). Raw multi-MB phone JPEGs are excluded from Git via `.gitignore`.

---

## Repository Structure

```text
xqr_paper.pdf    Compiled 11-page research paper (Zenodo DOI: 10.5281/zenodo.25656053)
src/xqr/         Encoder, blind decoder (v0.9.2), GF(256) RS ECC, codecs, palettes, shapes, CLI
scripts/         Dataset generation, benchmarks, JAB Code runner, 5-device ablation, ADB harness
benchmarks/      Datasets, consolidated CSV/JSON results, and generated PNG charts
research/        Domain write-ups (capacity, grayscale, colour, shape/hybrid, camera, feasibility, QR baseline)
docs/            Architecture, encoding/decoding specifications, and version history
experiments/     Standalone per-axis experiment runners
examples/        Verified sample symbols across all modalities + QR V40-L baseline
tests/           Unit, round-trip, integration, and simulated image-degradation tests
terms.md         Glossary of benchmark metrics and CSV columns
```

---

## Citation

```bibtex
@misc{pokhrel2026xqr,
  author       = {Pokhrel, Ananta},
  title        = {{XQR}: Feasibility, Algorithm Design, and Multi-Device Evaluation of
                  Single-Scan 8 {KiB} Binary Payloads in a 177$\times$177 Multi-State
                  2D Symbol Under Smartphone Screen-to-Camera Capture},
  year         = {2026},
  month        = dec,
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25656053},
  url          = {https://doi.org/10.5281/zenodo.25656053},
  note         = {Software and benchmark archive: https://doi.org/10.5281/zenodo.25655829}
}
```

Machine-readable citation metadata is available in [`CITATION.cff`](CITATION.cff).

## License

MIT — see [`LICENSE`](LICENSE).
