# Smartphone Screen-Capture Benchmark Report

> **Label**: **`Smartphone tested`** (`capture_medium = screen` — NOT printed paper).
> **Device**: Xiaomi `23053RN02A` (Android `15`, SDK `35`).
> **Timestamp**: `2026-12-20T06:14:44.501405+00:00` | **Suite**: `8k` | **Repeats**: `5` | **Shutter**: `volume_up` | **Settle**: `0.6s`.

| Case | Kind | States | ECC | Payload | LAB (`k/n`) | Wilson 95% CI | Mean SER (LAB) | RGB (`k/n`) | Mean SER (RGB) | Mean cap (ms) | Mean dec (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | `color` | 6 | 15% | 8,192 B | 5/5 (100%) | [56.5%, 100.0%] | 0.00213 | 5/5 | 0.00079 | 4365 | 680 |
| `color_n7_print_e20_8k` | `color` | 7 | 20% | 8,192 B | 5/5 (100%) | [56.5%, 100.0%] | 0.00296 | 5/5 | 0.00073 | 4225 | 685 |
| `color_n8_print_e25_8k` | `color` | 8 | 25% | 8,192 B | 5/5 (100%) | [56.5%, 100.0%] | 0.00327 | 5/5 | 0.00137 | 4269 | 748 |
| `color_n8_print_e27_8k` | `color` | 8 | 27% | 8,192 B | 5/5 (100%) | [56.5%, 100.0%] | 0.00407 | 5/5 | 0.00166 | 4372 | 801 |
| `color_n8_maxsep_e25_8k` | `color` | 8 | 25% | 8,192 B | 5/5 (100%) | [56.5%, 100.0%] | 0.00847 | 5/5 | 0.00292 | 4341 | 877 |
| `color_n8_maxsep_e27_8k` | `color` | 8 | 27% | 8,192 B | 5/5 (100%) | [56.5%, 100.0%] | 0.00935 | 5/5 | 0.00288 | 4361 | 848 |

> **Note on scope**: Real smartphone camera photographing a laptop screen (captures real optics, Bayer CFA,
> autofocus, display subpixels/moiré, ISP sharpening, and JPEG encoding — **not** paper/ink CMYK gamut or dot gain).
