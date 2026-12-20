# Smartphone Screen-Capture Benchmark Report

> **Label**: **`Smartphone tested`** (`capture_medium = screen` — NOT printed paper).
> **Device**: Xiaomi `2404ARN45A` (Android `15`, SDK `35`).
> **Timestamp**: `2026-12-20T06:01:57.465909+00:00` | **Suite**: `8k` | **Repeats**: `5` | **Shutter**: `volume_up` | **Settle**: `0.6s`.

| Case | Kind | States | ECC | Payload | LAB (`k/n`) | Wilson 95% CI | Mean SER (LAB) | RGB (`k/n`) | Mean SER (RGB) | Mean cap (ms) | Mean dec (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | `color` | 6 | 15% | 8,192 B | 0/5 (0%) | [0.0%, 43.5%] | 0.04058 | 0/5 | 0.04090 | 4251 | 652 |
| `color_n7_print_e20_8k` | `color` | 7 | 20% | 8,192 B | 0/5 (0%) | [0.0%, 43.5%] | 0.04229 | 0/5 | 0.04892 | 4126 | 791 |
| `color_n8_print_e25_8k` | `color` | 8 | 25% | 8,192 B | 0/5 (0%) | [0.0%, 43.5%] | 0.04825 | 0/5 | 0.05732 | 4127 | 818 |
| `color_n8_print_e27_8k` | `color` | 8 | 27% | 8,192 B | 2/5 (40%) | [11.8%, 76.9%] | 0.04557 | 0/5 | 0.05927 | 4020 | 765 |
| `color_n8_maxsep_e25_8k` | `color` | 8 | 25% | 8,192 B | 0/5 (0%) | [0.0%, 43.5%] | 0.06080 | 0/5 | 0.06191 | 4339 | 964 |
| `color_n8_maxsep_e27_8k` | `color` | 8 | 27% | 8,192 B | 0/5 (0%) | [0.0%, 43.5%] | 0.06837 | 0/5 | 0.07082 | 4116 | 1069 |

> **Note on scope**: Real smartphone camera photographing a laptop screen (captures real optics, Bayer CFA,
> autofocus, display subpixels/moiré, ISP sharpening, and JPEG encoding — **not** paper/ink CMYK gamut or dot gain).
