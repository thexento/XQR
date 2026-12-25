# Combined Smartphone Screen-Capture Benchmark Report (2 Devices)

> **Label**: **`Smartphone tested`** (`capture_medium = screen` — NOT printed paper).
> **Decoder**: `v0.9.1` (blind 9-point quadratic residual warp + tight 3×3 centre sampling + 3-iter core-margin colour EM).
> **Devices tested** (both Android 15, SDK 35, laptop LCD screen target):
> - **Phone #1**: Xiaomi `2404ARN45A` (`4000×3000`, ISO `204–310`, `1/50 s`) — `30` raw 8 KiB shots + `20/21` quick shots
> - **Phone #2**: Xiaomi `23053RN02A` (`4080×3072`, ISO `125–198`, `1/50 s`) — `30` raw 8 KiB shots
> **Physical print tests**: **None performed** (`Physically tested` = 0). Scope is real smartphone optics photographing a screen.

Charts: [`smartphone_two_device_8k.png`](../../../graphs/smartphone_two_device_8k.png) · [`smartphone_v090_vs_v091.png`](../../../graphs/smartphone_v090_vs_v091.png).

## 1. Raw Incompressible 8 KiB (8,192 B) Sweep — `v0.9.1` (`n = 5`/phone, `n = 10` pooled)

| Config | Phone #1 LAB | Phone #1 RGB | Phone #2 LAB | Phone #2 RGB | Pooled LAB (Wilson 95% CI) | Pooled RGB (Wilson 95% CI) | Pooled SER (LAB / RGB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | 0/5 (0.0253) | 0/5 (0.0172) | **5/5** (0.0021) | **5/5** (0.0008) | **5/10** [23.7%, 76.3%] | **5/10** [23.7%, 76.3%] | 0.0137 / **0.0090** |
| `color_n7_print_e20_8k` | 0/5 (0.0269) | 0/5 (0.0217) | **5/5** (0.0030) | **5/5** (0.0007) | **5/10** [23.7%, 76.3%] | **5/10** [23.7%, 76.3%] | 0.0149 / **0.0112** |
| `color_n8_print_e25_8k` | 4/5 (0.0272) | 5/5 (0.0207) | **5/5** (0.0033) | **5/5** (0.0014) | **9/10** [59.6%, 98.2%] | **10/10** [72.2%, 100.0%] | 0.0152 / **0.0110** |
| `color_n8_print_e27_8k` | 4/5 (0.0246) | 5/5 (0.0192) | **5/5** (0.0041) | **5/5** (0.0017) | **9/10** [59.6%, 98.2%] | **10/10** [72.2%, 100.0%] | 0.0143 / **0.0104** |
| `color_n8_maxsep_e25_8k` | 5/5 (0.0256) | 3/5 (0.0249) | **5/5** (0.0085) | **5/5** (0.0029) | **10/10** [72.2%, 100.0%] | **8/10** [49.0%, 94.3%] | 0.0170 / **0.0139** |
| `color_n8_maxsep_e27_8k` | 5/5 (0.0274) | 5/5 (0.0273) | **5/5** (0.0093) | **5/5** (0.0029) | **10/10** [72.2%, 100.0%] | **10/10** [72.2%, 100.0%] | 0.0184 / **0.0151** |

**Totals across 60 raw 8 KiB shots (2 phones, `v0.9.1`):**
- Phone #1 (`2404ARN45A`): `18/30` LAB (`60.0%`), `18/30` RGB (`60.0%`) — `10/10` on `N=8` RGB for `print e25/e27` and `maxsep e27`
- Phone #2 (`23053RN02A`): **`30/30` LAB (`100.0%`), `30/30` RGB (`100.0%`)** — mean RGB SER `0.00073–0.00292`
- Pooled: **`48/60` (`80.0%`)** in both LAB and RGB; **`N=8 @ 27% ECC` (`maxsep`)** achieved **`10/10` (`100%`) in both LAB and RGB**; **`N=8 @ 25%/27% ECC` (`print`)** achieved **`10/10` (`100%`) in RGB** and **`9/10` (`90%`) in LAB**.

## 2. Decoder Ablation on Phone #1 (`v0.9.0` → `v0.9.1`, same 30 raw 8 KiB photos)

| Config | `v0.9.0` LAB (`k/5`) | `v0.9.0` SER | `v0.9.1` LAB (`k/5`) | `v0.9.1` LAB SER | `v0.9.1` RGB (`k/5`) | `v0.9.1` RGB SER |
|---|---:|---:|---:|---:|---:|---:|
| `color_n6_print_e15_8k` | 0/5 | 0.0406 | **0/5** | 0.0253 | **0/5** | **0.0172** |
| `color_n7_print_e20_8k` | 0/5 | 0.0423 | **0/5** | 0.0269 | **0/5** | **0.0217** |
| `color_n8_print_e25_8k` | 0/5 | 0.0483 | **4/5** | 0.0272 | **5/5** | **0.0207** |
| `color_n8_print_e27_8k` | 2/5 | 0.0456 | **4/5** | 0.0246 | **5/5** | **0.0192** |
| `color_n8_maxsep_e25_8k` | 0/5 | 0.0608 | **5/5** | 0.0256 | **3/5** | **0.0249** |
| `color_n8_maxsep_e27_8k` | 0/5 | 0.0684 | **5/5** | 0.0274 | **5/5** | **0.0273** |

## 3. Phone #1 Quick Baseline Comparison (`quick` suite, `n = 3`/case, `20/21` photos captured)

| Case | Payload | `v0.9.0` (`k/n`) | `v0.9.1` LAB (`k/n`) | `v0.9.1` LAB SER | `v0.9.1` RGB (`k/n`) | `v0.9.1` RGB SER |
|---|---:|---:|---:|---:|---:|---:|
| `qr_v40_l` | 2,953 B | 1/3 | — | — | — | — |
| `binary_n2_e15` | 3,203 B | 3/3 | 3/3 | 0.0033 | — | — |
| `gray_n4_e15` | 6,402 B | 0/3 | 0/3 | 0.0562 | — | — |
| `gray_n6_e15_8k` | 8,192 B | 0/3 | 0/3 | 0.1578 | — | — |
| `color_n6_print_e15_8k` | 8,192 B | 0/3 | 0/3 | 0.0269 | 0/3 | 0.0240 |
| `color_n8_print_e25_8k` | 8,192 B | 2/3 | 3/3 | 0.0248 | 3/3 | 0.0228 |
| `color_n8_maxsep_e25_8k` | 8,192 B | 0/2 | 1/2 | 0.0328 | 2/2 | 0.0215 |

## 4. Key Empirical Takeaways

1. **Real smartphone 8 KiB single-scan recovery works on screen**: `color N=8 @ 27% ECC` (`8,240 B` capacity) decoded **10/10 (100%)** raw 8,192 B payloads across two different phones with `maxsep` (LAB & RGB) and `print` (RGB; 9/10 LAB). Every single XQR photo across all runs achieved **100% finder detection and 100% header decode** (`77/77`).
2. **Normalized RGB outperformed CIELAB on real screen captures**: On Phone #2, RGB cut SER by **2.5×–4×** on every single config (`print` `0.00073–0.00165` vs `0.00213–0.00407`). On Phone #1, RGB also lowered mean SER on all 6 configs (`0.0172–0.0273` vs `0.0246–0.0274`).
3. **Device-to-device optical variance is real**: Phone #2 (`ISO 125–198`, `4080×3072`) achieved 30/30 with SER < 0.35% in RGB even at `N=6 @ 15%` ECC, whereas Phone #1 (`ISO 310`, `4000×3000`) had ~10× higher SER (`1.7–2.7%`), making `≥ 25% ECC` essential for cross-device reliability.
4. **Grayscale fails on screen** (`SER 5.6%–15.8%`, `0/3` for `N=4` and `N=6` on Phone #1) due to sRGB/display gamma compression and adjacent-module optical bleed.
5. **What is still untested**: printed paper (`Physically tested`), non-Xiaomi/iOS cameras, harsh oblique angles, and mixed outdoor/indoor lighting.

Raw source files:
- `smartphone_trials.csv`, `smartphone_xiaomi_quick_v091_trials.csv`
- `smartphone_xiaomi_2404arn45a_8k_20261220_114405_trials.csv`, `smartphone_xiaomi_8k_v091_trials.csv`
- `smartphone_xiaomi_23053rn02a_8k_20261220_115639_trials.csv`
