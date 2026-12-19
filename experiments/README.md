# XQR Experiments

Standalone entry points for each experimental axis. All scripts reuse [`scripts/run_benchmarks.py`](../scripts/run_benchmarks.py) as the single source of truth so individual experiments stay consistent with the published CSV/JSON files under [`benchmarks/results/`](../benchmarks/results/).

| Path | Experiment | Output file |
|---|---|---|
| `binary/run.py` | Traditional QR V40 baseline (`segno` + `zbarimg`) & XQR binary (`N=2`) | `benchmarks/results/qr_baseline.csv` |
| `grayscale/run.py` | Experiment B — Grayscale `N=2..16` degradation sweep | `benchmarks/results/grayscale.csv` |
| `color/run.py` | Experiment C — Colour `print` vs `maxsep`, CIELAB vs RGB | `benchmarks/results/color.csv`, `color_palettes.json` |
| `shape/run.py` | Experiment D — Shape scale sweep (4–16 px) + degradation @ scale 12 | `benchmarks/results/shape.csv` |
| `hybrid/run.py` | Experiment E — Hybrid (`shape × 2-tone`, `N=4,6,8`) sweep | `benchmarks/results/hybrid.csv` |
| `compression.py` | Experiment A — 5 compression codecs × 9 datasets | `benchmarks/results/compression.csv`, `.json` |
| `stress_8kb.py` | 8 KiB (8,192 B) incompressible & compressible stress test | `benchmarks/results/stress_8kb.csv` |

Run any experiment from the repo root, e.g.:

```bash
.venv/bin/python experiments/color/run.py
.venv/bin/python experiments/stress_8kb.py
```

All camera-degradation results are strictly **`Simulated`** (no physical or smartphone captures).
