# XQR Experiments

Standalone entry points for each experimental axis. All scripts reuse [`scripts/run_benchmarks.py`](../scripts/run_benchmarks.py) as the single source of truth so individual runs stay consistent with the archived files under [`benchmarks/results/raw/simulation/`](../benchmarks/results/raw/simulation/).

| Path | Experiment | Output file |
|---|---|---|
| `binary/run.py` | Traditional QR V40 baseline (`segno` + `zbarimg`) & XQR binary (`N=2`) | `benchmarks/results/raw/simulation/qr_baseline.csv` |
| `grayscale/run.py` | Experiment B — Grayscale `N=2..16` degradation sweep | `benchmarks/results/raw/simulation/grayscale.csv` |
| `color/run.py` | Experiment C — Colour `print` vs. `maxsep`, CIELAB vs. RGB | `benchmarks/results/raw/simulation/color.csv`, `color_palettes.json` |
| `shape/run.py` | Experiment D — Shape scale sweep (4–16 px) + degradation @ scale 12 | `benchmarks/results/raw/simulation/shape.csv` |
| `hybrid/run.py` | Experiment E — Hybrid (`shape × 2-tone`, `N=4,6,8`) sweep | `benchmarks/results/raw/simulation/hybrid.csv` |
| `compression.py` | Experiment A — 5 compression codecs × 9 datasets | `benchmarks/results/raw/simulation/compression.csv`, `.json` |
| `stress_8kb.py` | 8 KiB (8,192 B) incompressible & compressible stress test | `benchmarks/results/raw/simulation/stress_8kb.csv` |

Additional top-level benchmark scripts live in `scripts/`:
- `scripts/run_multiseed_benchmarks.py` — 1,100 multi-seed `Simulated` trials with Wilson 95% CIs + `scale × ECC` sweep.
- `scripts/run_jabcode_benchmark.py` — official JAB Code 2.0.0 (`ISO/IEC 23634`) capacity & 987-trial `Simulated` comparison.
- `scripts/run_5device_ablation.py` — unmodified `v0.9.0 → v0.9.1 → v0.9.2` ablation across all 199 real XQR photos (`Smartphone tested`, `screen`).

Run any experiment from the repo root:

```bash
.venv/bin/python experiments/color/run.py
.venv/bin/python experiments/stress_8kb.py
```

All camera-degradation scripts under `experiments/` are strictly **`Simulated`** (no physical or smartphone captures).
