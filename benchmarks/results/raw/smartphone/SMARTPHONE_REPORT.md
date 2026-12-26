# Combined Smartphone Screen-Capture Benchmark Report (5 Devices, 217 Photos)

> **Label**: **`Smartphone tested`** (`capture_medium = screen` — NOT printed paper).
> **Decoder**: **`v0.9.2`** (blind Sobel edge-energy local lattice snapping + 9-point alignment phase lock + tight 3×3 centre sampling + 3-iter core-margin colour EM — 100% blind, zero ground truth).
> **Devices (3 brands, Android 11 / 15 / 16 / 17)**:
> - **Xiaomi `2404ARN45A`** (Android 15, `4000×3000`, ISO `204–310`) — 50 photos (`quick` + `8k`)
> - **Xiaomi `23053RN02A`** (Android 15, `4080×3072`, ISO `125–198`) — 30 photos (`8k`)
> - **realme `RMX3990`** (Android 16, `3072×4096`, ISO `125–400`) — 25 photos (`all`)
> - **Samsung `SM-A105F`** (Android 11, `4128×3096`, ISO `160–250`) — 40 photos (`all`)
> - **Samsung `SM-A556E`** (Android 17, `4080×2296`, ISO `50–250`) — 72 photos (2 × `all`)
> **Total XQR finder detection**: **`198/199` (`99.5%`)** across 217 total real photos.

Charts: [`smartphone_five_device_8k.png`](../../../graphs/smartphone_five_device_8k.png) · [`ablation_5devices.png`](../../../graphs/ablation_5devices.png) · [`smartphone_decoder_evolution.png`](../../../graphs/smartphone_decoder_evolution.png).

## 1. Pooled Results Across All 5 Smartphones (`v0.9.2`)

| Case | `2404ARN45A` (LAB) | `23053RN02A` (LAB) | `RMX3990` (LAB) | `SM-A105F` (LAB) | `SM-A556E` (LAB) | Pooled LAB (Wilson 95% CI) | Pooled RGB (Wilson 95% CI) | SER (LAB / RGB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `qr_v40_l` | 1/3 | — | 0/3 | 1/4 | 3/8 | **5/18 (27.8%)** `[12.5%, 50.9%]` | — | `—` |
| `binary_n2_e15` | 3/3 | — | 1/2 | 4/4 | 6/8 | **14/17 (82.4%)** `[59.0%, 93.8%]` | — | `0.0152` |
| `gray_n4_e15` | 1/3 | — | 1/2 | 0/4 | 0/7 | **2/16 (12.5%)** `[3.5%, 36.0%]` | — | `0.0865` |
| `gray_n6_e15_8k` | 0/3 | — | 0/2 | 0/4 | 0/7 | **0/16 (0.0%)** `[0.0%, 19.4%]` | — | `0.2037` |
| `color_n6_print_e15_8k` | 3/8 | 5/5 | 0/3 | 0/4 | 2/7 | **10/27 (37.0%)** `[21.5%, 55.8%]` | 13/27 (48.1%) `[30.7%, 66.0%]` | `0.0186` / `0.0190` |
| `color_n7_print_e20_8k` | 2/5 | 5/5 | 2/2 | 0/4 | 0/7 | **9/23 (39.1%)** `[22.2%, 59.2%]` | 10/23 (43.5%) `[25.6%, 63.2%]` | `0.0170` / `0.0178` |
| `color_n8_print_e25_8k` | 8/8 | 5/5 | 2/3 | 4/4 | 6/7 | **25/27 (92.6%)** `[76.6%, 97.9%]` | 22/27 (81.5%) `[63.3%, 91.8%]` | `0.0196` / `0.0459` |
| `color_n8_print_e27_8k` | 5/5 | 5/5 | 2/2 | 3/4 | 6/7 | **21/23 (91.3%)** `[73.2%, 97.6%]` | 18/23 (78.3%) `[58.1%, 90.3%]` | `0.0236` / `0.0518` |
| `color_n8_maxsep_e25_8k` | 7/7 | 5/5 | 3/3 | 0/4 | 0/7 | **15/26 (57.7%)** `[39.0%, 74.5%]` | 17/26 (65.4%) `[46.2%, 80.6%]` | `0.0411` / `0.0457` |
| `color_n8_maxsep_e27_8k` | 5/5 | 5/5 | 3/3 | 0/4 | 1/7 | **14/24 (58.3%)** `[38.8%, 75.5%]` | 15/24 (62.5%) `[42.7%, 78.8%]` | `0.0375` / `0.0495` |

## 2. Blind Decoder Evolution on Phone #1 (`Xiaomi 2404ARN45A`, same 30 raw 8 KiB photos)

| Config (`8,192 B` raw) | `v0.9.0` LAB | `v0.9.1` LAB | `v0.9.2` LAB | `v0.9.2` RGB | SER (`v0.9.0 → v0.9.1 → v0.9.2`) |
|---|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | 0/5 | 0/5 | **0/5** | **0/5** | `0.0406 → 0.0253 → 0.0109` |
| `color_n7_print_e20_8k` | 0/5 | 0/5 | **2/5** | **2/5** | `0.0423 → 0.0269 → 0.0079` |
| `color_n8_print_e25_8k` | 0/5 | 4/5 | **5/5** | **5/5** | `0.0483 → 0.0272 → 0.0156` |
| `color_n8_print_e27_8k` | 2/5 | 4/5 | **5/5** | **5/5** | `0.0456 → 0.0246 → 0.0136` |
| `color_n8_maxsep_e25_8k` | 0/5 | 5/5 | **5/5** | **5/5** | `0.0608 → 0.0256 → 0.0104` |
| `color_n8_maxsep_e27_8k` | 0/5 | 5/5 | **5/5** | **5/5** | `0.0684 → 0.0274 → 0.0110` |

## 3. Key Cross-Brand Takeaways (`Smartphone tested`, screen)

1. **Winner across all 5 phones (3 brands, Android 11–17)**: **`color_n8_print_e25_8k` (`8,465 B` cap, `8,192 B` raw payload)** achieved **`25/27 (92.6%)`** in LAB (`8/8` Xiaomi #1, `5/5` Xiaomi #2, `2/3` realme, `4/4` SM-A105F, `6/7` SM-A556E) — and **`color_n8_print_e27_8k`** hit **`21/23 (91.3%)`** in LAB.
2. **Why `print` beat `maxsep` across diverse ISPs**: `maxsep` (`(0,0,255)` / `(0,255,0)`) clipped on Samsung's ISP (`SM-A105F`: `0/4` `maxsep` vs `4/4` `print`; `SM-A556E`: `1/7` `maxsep` vs `6/7` `print`), while `print` stayed reliably separable in **CIELAB** across **all 5 devices**.
3. **Why CIELAB beat RGB cross-brand**: On `SM-A105F` (Android 11), `print N=8` hit `7/8` in **LAB** (`SER 0.019–0.028`) vs `0/8` in RGB (`SER 0.196–0.200`), making **CIELAB the safer universal default** even though RGB had slightly lower SER on Xiaomi #2.
4. **Zero-error 8 KiB on Xiaomi #2 (`23053RN02A`)**: `v0.9.2` reached **`SER = 0.0000`** (zero wrong modules out of 30,099!) across all 20 `print` photos (`N=6, 7, 8`).
5. **Baseline QR V40-L (`zbarimg`)**: only **`5/18 (27.8%)`** across the 4 phones that captured it, vs XQR `binary_n2_e15` at **`14/17 (82.4%)`** and `color_n8_print_e25_8k` at **`25/27 (92.6%)`**.
6. **Remaining scope gap**: laptop LCD screen captures only; **printed paper (`Physically tested`)** and **iOS** remain untested.
