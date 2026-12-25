# Smartphone Screen-Capture Benchmark Report

> **Label**: **`Smartphone tested`** (`capture_medium = screen` — NOT printed paper).
> **Device**: Xiaomi `2404ARN45A` (Android `15`, SDK `35`).
> **Timestamp**: `2026-12-20T05:45:50.906434+00:00` | **Suite**: `quick` | **Repeats**: `3` | **Shutter**: `volume_up`.

| Case | Kind | States | ECC | Payload | Pass (`k/n`) | Pass rate | Wilson 95% CI | Mean SER | Mean capture (ms) | Mean decode (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `qr_v40_l` | `qr_v40_baseline` | 2 | 7% | 2,953 B | 1/3 | 33.3% | [6.2%, 79.2%] | — | 4967 | 1517 |
| `binary_n2_e15` | `binary` | 2 | 15% | 3,203 B | 3/3 | 100.0% | [43.9%, 100.0%] | 0.00577 | 4060 | 784 |
| `gray_n4_e15` | `grayscale` | 4 | 15% | 6,402 B | 0/3 | 0.0% | [0.0%, 56.1%] | 0.08450 | 4134 | 1043 |
| `gray_n6_e15_8k` | `grayscale` | 6 | 15% | 8,192 B | 0/3 | 0.0% | [0.0%, 56.1%] | 0.18820 | 4154 | 1033 |
| `color_n6_print_e15_8k` | `color` | 6 | 15% | 8,192 B | 0/3 | 0.0% | [0.0%, 56.1%] | 0.02684 | 4095 | 1065 |
| `color_n8_print_e25_8k` | `color` | 8 | 25% | 8,192 B | 2/3 | 66.7% | [20.8%, 93.8%] | 0.03960 | 4088 | 1092 |
| `color_n8_maxsep_e25_8k` | `color` | 8 | 25% | 8,192 B | 0/3 | 0.0% | [0.0%, 56.1%] | 0.04965 | 6224 | 1056 |

> **Note on scope**: These measurements come from a real smartphone camera photographing a laptop screen.
> They capture real lens optics, Bayer CFA, autofocus, moiré/display subpixels, ISP sharpening, and JPEG encoding,
> **not** paper/ink CMYK gamut, dot gain, or printed-surface glare.
