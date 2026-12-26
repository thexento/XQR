#!/usr/bin/env python3
"""Build consolidated benchmarks/results/README.md and all_results.json
from verified raw files under benchmarks/results/raw/.

Never fabricates missing device data; unverified devices without raw captures
or logs are listed only under 'Pending / Unverified Devices'.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "benchmarks" / "results"
RAW_SIM = RESULTS_DIR / "raw" / "simulation"
RAW_PHONE = RESULTS_DIR / "raw" / "smartphone"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    sim_summary = _read_json(RAW_SIM / "summary.json")
    cap_rows = _read_json(RAW_SIM / "capacity.json")
    comp_rows = _read_json(RAW_SIM / "compression.json")
    ms_summary = _read_json(RAW_SIM / "multiseed_summary.json")
    se_summary = _read_json(RAW_SIM / "scale_ecc_summary.json")
    palettes = _read_json(RAW_SIM / "color_palettes.json")
    phone = _read_json(RAW_PHONE / "smartphone_combined_summary.json")
    qr_rows = _read_csv(RAW_SIM / "qr_baseline.csv")

    combined = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "labels_present": ["Theoretical", "Digitally tested", "Simulated", "Smartphone tested"],
        "printed_paper_tests_performed": False,
        "simulation_summary": sim_summary,
        "capacity_ecc15": [r for r in cap_rows if r["ecc_pct"] == 15],
        "color_palettes_lab_delta_e": palettes,
        "multiseed_summary": ms_summary,
        "scale_ecc_summary": se_summary,
        "smartphone_screen_verified": phone,
        "pending_unverified_devices": [
            {
                "device": "OnePlus Nord CE4",
                "status": "unverified_no_raw_data",
                "note": "Informally reported as passing by author; no raw photos, CSV logs, SER, or EXIF available — excluded from all metrics.",
            },
            {
                "device": "Nothing Phone (4a)",
                "status": "unverified_no_raw_data",
                "note": "Informally reported as passing by author; no raw photos, CSV logs, SER, or EXIF available — excluded from all metrics.",
            },
        ],
    }
    (RESULTS_DIR / "all_results.json").write_text(json.dumps(combined, indent=2), encoding="utf-8")

    # Build one crisp consolidated Markdown dashboard.
    lines = [
        "# XQR — Consolidated Benchmark Results",
        "",
        "Instead of hunting through dozens of CSV/JSON files, this page brings every **verified** XQR result together in one place.",
        "All original raw files are preserved untouched in [`raw/simulation/`](raw/simulation/) and [`raw/smartphone/`](raw/smartphone/),",
        "and the combined machine-readable bundle lives in [`all_results.json`](all_results.json).",
        "",
        "> **Metric definitions**: see [`terms.md`](../../terms.md) (explains `SER`, `Wilson 95% CI`, `LAB` vs `RGB`, `Pooled`, `ECC`, and every CSV column).",
        "> **Evidence labels**: `Theoretical` · `Digitally tested` · `Simulated` · `Smartphone tested` (`capture_medium = screen`).",
        "> **Printed-paper (`Physically tested`)**: **None performed.**",
        "",
        "---",
        "",
        "## 1. Real Smartphone Screen Captures — Verified (5 Devices, 217 Photos) [`Smartphone tested`, `screen`]",
        "",
        "**Decoder**: **`v0.9.2`** (blind Sobel edge-energy local lattice snapping + 9-point alignment phase lock + tight 3×3 centre sampling + 3-iter core-margin colour EM).",
        "**Verified devices (3 brands, Android 11 / 15 / 16 / 17)**: Xiaomi `2404ARN45A`, Xiaomi `23053RN02A`, realme `RMX3990`, Samsung `SM-A105F`, Samsung `SM-A556E`.",
        f"**Finder detection**: **`{phone['total_xqr_finder_contours']} / {phone['total_xqr_photos']} ({100*phone['total_xqr_finder_contours']/phone['total_xqr_photos']:.1f}%)`** across `{phone['total_real_photos']}` real photos.",
        "",
        "| Case | `2404ARN45A` | `23053RN02A` | `RMX3990` | `SM-A105F` | `SM-A556E` | Pooled LAB (Wilson 95% CI) | Pooled RGB (Wilson 95% CI) | SER (LAB / RGB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in phone["pooled_summary_v092"]:
        pd = r["per_device_lab"]
        llo, lhi = r["ci95_lab"]
        ser_l = f"{r['ser_lab']:.4f}" if r["ser_lab"] is not None else "—"
        if r["pass_rgb"] is not None:
            rlo, rhi = r["ci95_rgb"]
            rgb_col = f"{r['pass_rgb']}/{r['n_pooled']} ({r['rate_rgb']*100:.1f}%) `[{rlo*100:.1f}%, {rhi*100:.1f}%]`"
            ser_col = f"`{ser_l}` / `{r['ser_rgb']:.4f}`"
        else:
            rgb_col = "—"
            ser_col = f"`{ser_l}`"
        lines.append(
            f"| `{r['case_id']}` | {pd['xiaomi_2404arn45a']} | {pd['xiaomi_23053rn02a']} | "
            f"{pd['realme_rmx3990']} | {pd['samsung_sm_a105f']} | {pd['samsung_sm_a556e']} | "
            f"**{r['pass_lab']}/{r['n_pooled']} ({r['rate_lab']*100:.1f}%)** `[{llo*100:.1f}%, {lhi*100:.1f}%]` | "
            f"{rgb_col} | {ser_col} |"
        )

    lines.extend(
        [
            "",
            "- **Cross-brand winner (`8,192 B` raw)**: **`color_n8_print_e25_8k`** (`25/27 = 92.6%` LAB) and **`color_n8_print_e27_8k`** (`21/23 = 91.3%` LAB) — **`46/50 (92.0%)` combined across all 5 phones!**",
            "- **Palette portability insight**: `maxsep` hit **`23/23 (100%)`** on Xiaomi + realme, yet collapsed to **`1/22 (4.5%)`** on Samsung ISPs (`SM-A105F` + `SM-A556E`). The softer **`print` palette + CIELAB** generalised cleanly across all 3 brands.",
            "- **Blind decoder evolution on Xiaomi #1 (same 30 raw 8 KiB photos)**: `v0.9.0` (`2/20 = 10%` on `N=8`) → `v0.9.1` (`18/20 = 90%`) → **`v0.9.2` (`20/20 = 100%` in both LAB and RGB!)**.",
            "- Detailed per-device reports: [`raw/smartphone/SMARTPHONE_REPORT.md`](raw/smartphone/SMARTPHONE_REPORT.md).",
            "- Charts: [`smartphone_five_device_8k.png`](../graphs/smartphone_five_device_8k.png) · [`smartphone_decoder_evolution.png`](../graphs/smartphone_decoder_evolution.png).",
            "",
            "### Pending / Unverified Devices (NOT Included in Metrics)",
            "",
            "| Device | Status | Reason excluded |",
            "|---|---|---|",
            "| OnePlus Nord CE4 | *Unverified — no raw data* | Author reported informal successful runs, but no captured photos, CSV trial logs, SER values, or EXIF metadata are present in the repository. **Re-run `scripts/run_smartphone_bench.py` (or share logs) to add measured rows.** |",
            "| Nothing Phone (4a) | *Unverified — no raw data* | Same as above: no raw photos, CSV logs, SER, or EXIF available. Excluded to keep all reported statistics strictly verifiable. |",
            "",
            "---",
            "",
            "## 2. Theoretical Capacity Table (177×177, ECC 15%) [`Theoretical`]",
            "",
            "| `N` | Data modules `M` | Packing `(k, b)` | Bits/sym | Raw bytes `T` | Usable @15% ECC | Parity | RS blocks | Fits 8 KiB raw? |",
            "|---:|---:|---|---:|---:|---:|---:|---:|:---:|",
        ]
    )
    for r in [x for x in cap_rows if x["ecc_pct"] == 15]:
        lines.append(
            f"| {r['states']} | {r['data_modules']:,} | `({r['packing_k']}, {r['packing_b']})` | "
            f"{r['bits_per_symbol']:.4f} | {r['raw_bytes']:,} | **{r['data_bytes']:,}** | "
            f"{r['parity_bytes']:,} | {r['rs_blocks']} | {'Yes' if r['fits_8kib_raw'] else 'No'} |"
        )

    lines.extend(
        [
            "",
            "Charts: [`capacity_vs_states.png`](../graphs/capacity_vs_states.png) · [`xqr_vs_qr_capacity.png`](../graphs/xqr_vs_qr_capacity.png).",
            "",
            "---",
            "",
            "## 3. Multi-Seed Simulation Summary (`n = 20` seeds/condition, Wilson 95% CI) [`Simulated`]",
            "",
            "| Config | Payload | `camera_mild` | `camera_moderate` | `camera_severe` | `bayer_jpeg_q75` | `cmyk_cam_mild` | `motion_blur_5` |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    ms_map = {(r["config"], r["condition"]): r for r in ms_summary}
    for cfg in dict.fromkeys(r["config"] for r in ms_summary):
        plen = ms_map[(cfg, "camera_mild")]["payload_bytes"]
        def _cell(cond: str) -> str:
            x = ms_map[(cfg, cond)]
            return f"{x['n_pass']}/{x['n_trials']} ({x['pass_rate']*100:.0f}%)"
        lines.append(
            f"| `{cfg}` | {plen:,} B | {_cell('camera_mild')} | {_cell('camera_moderate')} | "
            f"**{_cell('camera_severe')}** | {_cell('bayer_jpeg_q75')} | {_cell('cmyk_cam_mild')} | {_cell('motion_blur_5')} |"
        )

    qr_sim = [r for r in qr_rows if r["label"] == "Simulated"]
    qr_ok = sum(1 for r in qr_sim if r["success"] == "True")
    lines.extend(
        [
            "",
            f"- **QR V40 baseline (`segno` + `zbarimg`)**: `{qr_ok}/{len(qr_sim)}` simulated trials passed (`camera_mild` & `camera_moderate` perspective jitters failed).",
            "- Full multi-seed + `scale × ECC` tables: [`raw/simulation/MULTISEED_REPORT.md`](raw/simulation/MULTISEED_REPORT.md) · [`raw/simulation/REPORT.md`](raw/simulation/REPORT.md).",
            "- Charts: [`multiseed_pass_rates_ci.png`](../graphs/multiseed_pass_rates_ci.png) · [`multiseed_ser_curves.png`](../graphs/multiseed_ser_curves.png) · [`scale_ecc_heatmap.png`](../graphs/scale_ecc_heatmap.png) · [`compression_ratios.png`](../graphs/compression_ratios.png) · [`grayscale_degradation.png`](../graphs/grayscale_degradation.png) · [`color_palettes_degradation.png`](../graphs/color_palettes_degradation.png) · [`shape_hybrid_scale_degradation.png`](../graphs/shape_hybrid_scale_degradation.png) · [`stress_8kb_comparison.png`](../graphs/stress_8kb_comparison.png).",
            "",
            "---",
            "",
            "## 4. Compression Snapshot (Best Codec per Dataset) [`Digitally tested`]",
            "",
            "| Dataset | Original | Best codec | Compressed | Ratio | Fits N=2 / N=4 / N=6 / N=8 (@15%) |",
            "|---|---:|---|---:|---:|:---:|",
        ]
    )
    by_ds: dict[str, list[dict[str, Any]]] = {}
    for r in comp_rows:
        by_ds.setdefault(r["dataset"], []).append(r)
    for ds, items in sorted(by_ds.items()):
        b = min(items, key=lambda x: x["compressed_bytes"])
        fits = f"{'Y' if b['fits_n2_ecc15'] else 'N'} / {'Y' if b['fits_n4_ecc15'] else 'N'} / {'Y' if b['fits_n6_ecc15'] else 'N'} / {'Y' if b['fits_n8_ecc15'] else 'N'}"
        lines.append(
            f"| `{ds}` | {b['original_bytes']:,} B | `{b['codec']}` | {b['compressed_bytes']:,} B | {b['ratio']:.4f} | {fits} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Folder Layout",
            "",
            "```",
            "benchmarks/results/",
            "├── README.md              <- This single combined report",
            "├── all_results.json       <- Single combined JSON of verified summaries",
            "└── raw/",
            "    ├── simulation/        <- Raw CSV/JSON/MD from run_benchmarks.py & run_multiseed_benchmarks.py",
            "    └── smartphone/        <- Raw per-phone CSV/JSON/MD from run_smartphone_bench.py & rescore_smartphone.py",
            "```",
        ]
    )
    (RESULTS_DIR / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Wrote benchmarks/results/README.md and benchmarks/results/all_results.json")


if __name__ == "__main__":
    main()
