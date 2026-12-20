# XQR — Extended QR

XQR is an experimental, research-driven investigation into how much binary data can be
stored in a single, fixed-size **177 × 177** QR-sized symbol and reliably recovered.

The physical reference is **QR Code Version 40** (`177 × 177` modules), whose byte-mode
capacities (verified with `segno`, `boost_error=False`) are: **L = 2,953 B**,
**M = 2,331 B**, **Q = 1,663 B**, **H = 1,273 B**. XQR investigates whether multi-state
modules (`grayscale`, `color`, `shape`, or `hybrid` shape × tone) can reach **~8 KiB
(8,192 B)** in a single scan without sacrificing error correction.

## Status & Honesty Labels

This repository is a research prototype, **not** a production standard and **not**
compatible with ordinary QR scanners. Every result is labelled as one of:

| Label | Meaning |
|---|---|
| `Theoretical` | Derived from exact layout geometry and mathematics |
| `Digitally tested` | Lossless software encode → decode round-trip |
| `Simulated` | Generated digitally and degraded by a software model |
| `Physically tested` | Printed and captured with a real camera *(none performed)* |
| `Smartphone tested` | Captured with a smartphone camera *(none performed)* |

> **No physical or smartphone tests have been performed.** This environment is headless;
> all camera-pipeline results are strictly `Simulated`. Do not treat XQR as proven for
> real smartphone scanning until the hardware validation protocol in
> [`research/CAMERA_COMPATIBILITY.md`](research/CAMERA_COMPATIBILITY.md) is completed.

## Quick start

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m xqr.cli --help
```

Show the theoretical capacity table, encode, inspect, and decode:

```bash
PYTHONPATH=src .venv/bin/python -m xqr.cli capacity --ecc-pct 15
PYTHONPATH=src .venv/bin/python -m xqr.cli encode benchmarks/datasets/payloads/sample_random_8k.bin -o /tmp/xqr.png --kind color --states 8 --ecc-pct 25 --scale 6
PYTHONPATH=src .venv/bin/python -m xqr.cli info /tmp/xqr.png
PYTHONPATH=src .venv/bin/python -m xqr.cli decode /tmp/xqr.png -o /tmp/recovered.bin
```

Run the test suite:

```bash
.venv/bin/python -m pytest
```

Regenerate datasets, benchmarks, and charts:

```bash
.venv/bin/python scripts/generate_datasets.py
.venv/bin/python scripts/run_benchmarks.py
.venv/bin/python scripts/generate_examples.py
```

## Exact Capacity Table (`Theoretical`)

XQR reserves **1,166** fixed modules (3 finders, separators, timing, 6 alignment patterns,
and 4 × 128-bit header) plus **`8N`** calibration modules, leaving **`M(N) = 30,163 - 8N`**
data modules packed strictly with exact block coding `b = floor(log2(N^k))`:

| `N` | `M(N)` | `(k, b)` | Bits/sym | Raw bytes `T` | Data @15% ECC | Parity @15% | RS blocks | Fits 8 KiB raw? |
|---:|---:|---|---:|---:|---:|---:|---:|:---:|
| 2 | 30,147 | `(1, 1)` | 1.0000 | 3,768 | 3,203 | 565 | 27 | No |
| 3 | 30,139 | `(12, 19)` | 1.5833 | 5,963 | 5,069 | 894 | 43 | No |
| 4 | 30,131 | `(1, 2)` | 2.0000 | 7,532 | 6,402 | 1,130 | 54 | No |
| 5 | 30,123 | `(28, 65)` | 2.3214 | 8,734 | 7,424 | 1,310 | 62 | No (needs ≤ 6.2% ECC) |
| 6 | 30,115 | `(12, 31)` | 2.5833 | 9,722 | **8,264** | 1,458 | 69 | **Yes (99.1% full)** |
| 7 | 30,107 | `(31, 87)` | 2.8065 | 10,559 | 8,975 | 1,584 | 75 | Yes |
| 8 | 30,099 | `(1, 3)` | 3.0000 | 11,287 | **9,594** | 1,693 | 80 | Yes (85.4% full) |
| 16 | 30,035 | `(1, 4)` | 4.0000 | 15,017 | 12,764 | 2,253 | 107 | Yes |

## Feasibility Verdict

**Conditionally YES in simulation — NOT YET PROVEN on real smartphones.**

- **Raw incompressible 8,192 B** (`Theoretical` / `Digitally tested` / `Simulated`):
  `N ≤ 4` cannot fit 8 KiB even with 0% ECC. In multi-seed testing (`n = 20` seeds/condition,
  Wilson 95% CIs; [`MULTISEED_REPORT.md`](benchmarks/results/MULTISEED_REPORT.md)),
  **`color N=6 (print) @ 15% ECC`** (`8,264 B`, `99.1%` full) achieved **20/20 (100%, CI [83.9%, 100%])**
  across all 7 simulated conditions (including Bayer demosaicing, approximate CMYK gamut,
  motion blur, and `camera_severe`); **`color N=8 (maxsep) @ 25%`** passed **19/20 (95%)** on
  `camera_severe`, **`color N=8 (print) @ 25%`** passed **14/20 (70%)**, and **`grayscale N=6 @ 15%`**
  passed **11/20 (55%)** (all four passed 20/20 on mild, moderate, Bayer, CMYK, and motion blur).
  In the `scale × ECC` sweep (`n = 10`/cell), `scale = 3 px` failed 0/10 everywhere while
  **`scale ≥ 6 px`** reached 10/10 for every tested config.
  `hybrid` (`shape × 2-tone`) required `scale=12` and failed moderate/severe simulated camera sweeps (4/6, 1-seed).
- **Compressible 8,192 B** (`Digitally tested`): `brotli` compresses `sample_json.json`
  to `476 B` (5.8%), so even **binary `N=2 @ 15% ECC`** carries it easily. This is a
  compression benefit, **not** raw capacity.
- **Physical/smartphone readiness**: **Unproven** (zero physical tests performed).

See [`research/FEASIBILITY_REPORT.md`](research/FEASIBILITY_REPORT.md) for the full
breakdown and [`benchmarks/results/REPORT.md`](benchmarks/results/REPORT.md) for raw data
and charts.

## Repository map

```
research/        capacity, grayscale, colour, shape/hybrid, camera, feasibility, QR baseline, references
docs/            ARCHITECTURE, ENCODING_SPECIFICATION, DECODING_SPECIFICATION, VERSION_HISTORY
src/xqr/         encoder, decoder, RS ECC, compression, palettes, shapes, calibration, simulation, CLI
experiments/     standalone per-axis experiment runners (binary, grayscale, color, shape, hybrid, compression, 8 KiB)
scripts/         generate_datasets.py, run_benchmarks.py, generate_examples.py, qr_capacity_table.py
benchmarks/      representative datasets, CSV/JSON results, summary report, PNG charts
tests/           unit, round-trip, integration, and simulated image-degradation tests
examples/        generated PNG example symbols for binary, grayscale, colour, shape, hybrid
```

## Licence

MIT. See [`LICENSE`](LICENSE).
