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
| `Physically tested` | Printed on paper and captured with a real camera *(none performed yet)* |
| `Smartphone tested` | Captured with real smartphone cameras — laptop screen target (`capture_medium = screen`) |

> **Scope note:** Real `Smartphone tested` results (`v0.9.1`, **2 Xiaomi Android 15 devices, 80 total captures**
> photographing a laptop LCD screen) are now included. **Printed-paper (`Physically tested`) tests and non-Xiaomi/iOS
> camera tests have not been performed yet.** See [`benchmarks/results/README.md`](benchmarks/results/README.md).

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

**YES on real smartphone screen captures (`v0.9.1`, 2 Android 15 devices) — NOT YET PROVEN on printed paper.**

- **Real smartphone screen captures (`Smartphone tested`, `capture_medium = screen`, `v0.9.1` blind decoder)**:
  Across **60 raw incompressible 8,192 B captures** on Xiaomi `2404ARN45A` (`4000×3000`, ISO `204–310`)
  and Xiaomi `23053RN02A` (`4080×3072`, ISO `125–198`) ([`benchmarks/results/README.md`](benchmarks/results/README.md)):
  - **`color N=8 @ 27% ECC` (`maxsep`, `8,240 B` cap)**: **`10/10` (`100%`, Wilson 95% CI `[72.2%, 100.0%]`)** in both LAB and RGB.
  - **`color N=8 @ 25%` & `@ 27% ECC` (`print`)**: **`10/10` (`100%`)** in RGB (`9/10` in LAB) with lower mean SER (`0.0105–0.0110` RGB).
  - **Phone #2**: **`30/30` (`100%`)** across all 6 configs including `N=6 @ 15%` (RGB SER `0.00073–0.00292`).
  - **Phone #1**: `18/30` (`60%`) — `v0.9.1` blind 9-point polywarp + tight sampling + core-margin EM boosted `N=8` from `2/20` (`v0.9.0`) to `18/20` (`90%`).
  - **Finder + header detection**: `77/77` (`100%`) across all real XQR photos.
  - **Grayscale (`N=4, 6`) failed on screen** (`0/3` each, SER `5.6%–15.8%`) due to display gamma and optical bleed.
- **Simulated benchmarks (`Simulated`, `n = 20` seeds/cell)**:
  [`MULTISEED_REPORT.md`](benchmarks/results/raw/simulation/MULTISEED_REPORT.md) — `color N=6 (print) @ 15%` hit **20/20**
  across all 7 simulated conditions (`color N=8 maxsep @ 25%`: **19/20** severe; `scale ≥ 6 px`: **10/10**
  everywhere under moderate camera). Note that real phone variance proved `15–20%` ECC too thin on Phone #1.
- **Compressible 8,192 B** (`Digitally tested`): `brotli` compresses `sample_json.json`
  to `476 B` (5.8%), so even **binary `N=2 @ 15% ECC`** carries it easily (compression benefit, **not** raw capacity).
- **Printed paper (`Physically tested`)**: **Unproven** (zero ink/paper tests performed).

Run your own automated USB+ADB phone test with [`scripts/run_smartphone_bench.py`](scripts/run_smartphone_bench.py)
(guide: [`benchmarks/SMARTPHONE_TEST_GUIDE.md`](benchmarks/SMARTPHONE_TEST_GUIDE.md)).

See [`research/FEASIBILITY_REPORT.md`](research/FEASIBILITY_REPORT.md) for the full
breakdown and [`benchmarks/results/README.md`](benchmarks/results/README.md) for consolidated data
and charts (raw files in `benchmarks/results/raw/`).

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
