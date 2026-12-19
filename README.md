# XQR — Extended QR

XQR is an experimental, research-driven investigation into how much binary data can be
reliably stored in a single, fixed-size, QR-like image using ordinary smartphone cameras.

The physical reference is **QR Code Version 40**: a 177 × 177 module grid. Traditional
QR Version 40 at error-correction level L stores at most **2,953 bytes** in byte mode.
XQR asks whether a multi-state module alphabet (grayscale, colour, shape, or hybrid) can
raise that capacity without increasing the physical dimensions.

## Status

This repository is a research prototype, not a production encoding standard.
It is **not compatible with ordinary QR scanners**. The only QR-compatible component is
the conventional QR baseline used for comparison.

Every result is labelled as one of:

| Label | Meaning |
|---|---|
| Theoretical | Derived from mathematics/specification only |
| Simulated | Generated digitally and degraded by a software model |
| Digitally tested | Round-tripped through the software encoder/decoder without camera simulation |
| Physically tested | Printed and captured with a real camera |
| Smartphone tested | Captured with a smartphone camera |

**No physical or smartphone tests have been performed in this environment.** Simulated
camera results are explicitly marked as such.

## Quick start

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m xqr.cli --help
```

Run the test suite:

```bash
.venv/bin/python -m pytest
```

Run the benchmark suite (regenerates `benchmarks/results/` and graphs):

```bash
.venv/bin/python scripts/run_benchmarks.py
```

## Repository map

```
research/        evidence, capacity mathematics, feasibility analysis
docs/            architecture and format specifications
src/xqr/         encoder, decoder, error correction, symbols, calibration
experiments/     focused experiment scripts for each encoding family
benchmarks/      datasets, machine-readable results, reports, graphs
tests/           unit, round-trip, integration and image-degradation tests
examples/        generated example symbols
```

## Headline result

The mathematical ceiling is straightforward: a 177 × 177 grid with `M` usable modules
and `N` distinguishable states carries at most `M · log2(N)` bits before error
correction. With a practical layout (`M ≈ 30,227` data modules):

| States | Bits/module | Raw capacity | 8 KB possible before ECC? |
|---:|---:|---:|---|
| 2 | 1.000 | 3,778 B | No |
| 4 | 2.000 | 7,557 B | No |
| 6 | 2.500 (block-coded) | ~9,446 B | Yes, but ECC must be < 15% |
| 8 | 3.000 | 11,335 B | Yes, with up to ~29% ECC |

The engineering question is therefore not whether 8 KB is mathematically possible, but
whether six or eight states can be classified reliably enough by a smartphone camera to
leave room for error correction. The feasibility report answers that question with
measured simulation data.

## Licence

MIT. See `LICENSE`.
