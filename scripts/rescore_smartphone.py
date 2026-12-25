#!/usr/bin/env python3
"""Re-score an existing smartphone capture folder using the current decoder (e.g. v0.9.1)
and produce an honest side-by-side comparison report against the original CSV."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from run_smartphone_bench import build_suite
from xqr.decoder import decode_image


def wilson_ci_95(ok: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = ok / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / d
    h = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--captures-dir", required=True)
    p.add_argument("--orig-csv", required=True)
    p.add_argument("--suite", choices=["quick", "8k", "full"], required=True)
    p.add_argument("--repeats", type=int, required=True)
    p.add_argument("--out-prefix", required=True)
    args = p.parse_args()

    cap_dir = Path(args.captures_dir)
    orig_rows = list(csv.DictReader(Path(args.orig_csv).open(encoding="utf-8")))
    # Use the ORIGINAL suite order (note: quick v0.9.0 had gray_n6 instead of color_n7).
    if args.suite == "quick" and any(r["case_id"] == "gray_n6_e15_8k" for r in orig_rows):
        from xqr.capacity import block_geometry, capacity_report
        from xqr.encoder import encode_payload
        def _cap(st, ecc): return block_geometry(capacity_report(st, "grayscale").raw_bytes, ecc).data_bytes
        specs = [
            ("qr_v40_l", None),
            ("binary_n2_e15", ("binary", 2, 15, "print", _cap(2, 15), 4)),
            ("gray_n4_e15", ("grayscale", 4, 15, "print", _cap(4, 15), 4)),
            ("gray_n6_e15_8k", ("grayscale", 6, 15, "print", 8192, 4)),
            ("color_n6_print_e15_8k", ("color", 6, 15, "print", 8192, 4)),
            ("color_n8_print_e25_8k", ("color", 8, 25, "print", 8192, 4)),
            ("color_n8_maxsep_e25_8k", ("color", 8, 25, "maxsep", 8192, 4)),
        ]
        symbols = []
        idx = 0
        for rep in range(1, args.repeats + 1):
            for cid, cfg in specs:
                if cfg is None:
                    symbols.append((cid, None))
                else:
                    kind, st, ecc, fam, plen, sc = cfg
                    rng = np.random.default_rng(9000 + idx * 17)
                    pl = rng.integers(0, 256, size=plen, dtype=np.uint8).tobytes()
                    symbols.append((cid, encode_payload(pl, states=st, kind=kind, ecc_pct=ecc, compression="none", color_family=fam, scale=sc)))
                idx += 1
    else:
        cases = build_suite(args.suite, args.repeats)
        symbols = [(c.case_id, c.symbol) for c in cases]

    out_rows: list[dict[str, Any]] = []
    for row, (cid, sym) in zip(orig_rows, symbols):
        if sym is None or not row["photo_file"]:
            continue
        path = str(cap_dir / row["photo_file"])
        res_lab = decode_image(path, truth=sym, color_space="lab")
        res_rgb = decode_image(path, truth=sym, color_space="rgb") if sym.kind == "color" else None
        out_rows.append(
            {
                "label": "Smartphone tested",
                "capture_medium": "screen",
                "device_model": row["device_model"],
                "case_id": cid,
                "kind": sym.kind,
                "states": sym.states,
                "ecc_pct": sym.ecc_pct,
                "payload_bytes": len(sym.payload),
                "photo_file": row["photo_file"],
                "orig_success": row["success"] == "True",
                "orig_ser": float(row["ser"]),
                "v091_success_lab": bool(res_lab.success and res_lab.payload == sym.payload),
                "v091_ser_lab": round(float(res_lab.stats.get("symbol_error_rate", -1.0)), 6),
                "v091_success_rgb": bool(res_rgb.success and res_rgb.payload == sym.payload) if res_rgb else "",
                "v091_ser_rgb": round(float(res_rgb.stats.get("symbol_error_rate", -1.0)), 6) if res_rgb else "",
                "v091_decode_ms": round(res_lab.decode_time_ms, 1),
                "v091_error": res_lab.error or "",
            }
        )

    csv_out = ROOT / "benchmarks" / "results" / "raw" / "smartphone" / f"{args.out_prefix}_trials.csv"
    with csv_out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    groups: dict[str, list[dict[str, Any]]] = {}
    for r in out_rows:
        groups.setdefault(r["case_id"], []).append(r)

    print(f"\n=== {args.out_prefix} (Smartphone tested, screen) ===")
    print(f"{'case_id':24s} {'v0.9.0':>14s} {'v0.9.1 LAB':>16s} {'v0.9.1 RGB':>16s}")
    lines = [
        f"# Smartphone Re-Score Report: `{args.out_prefix}`",
        "",
        "> **Label**: **`Smartphone tested`** (`capture_medium = screen`).",
        f"> Same exact photos from `{cap_dir.name}` decoded with `v0.9.1` (9-pt polywarp + tight sampling + colour core-margin EM, 100% blind).",
        "",
        "| Case | Payload | `v0.9.0` (`k/n`) | `v0.9.0` SER | `v0.9.1` LAB (`k/n`) | Wilson 95% CI | `v0.9.1` LAB SER | `v0.9.1` RGB (`k/n`) | `v0.9.1` RGB SER |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    summary = []
    for cid, items in groups.items():
        n = len(items)
        o_ok = sum(1 for r in items if r["orig_success"])
        o_ser = float(np.mean([r["orig_ser"] for r in items]))
        n_ok = sum(1 for r in items if r["v091_success_lab"])
        n_ser = float(np.mean([r["v091_ser_lab"] for r in items]))
        lo, hi = wilson_ci_95(n_ok, n)
        rgb_items = [r for r in items if r["v091_success_rgb"] != ""]
        rgb_str = "—"
        rgb_ser_str = "—"
        if rgb_items:
            rk = sum(1 for r in rgb_items if r["v091_success_rgb"])
            rs = float(np.mean([r["v091_ser_rgb"] for r in rgb_items]))
            rgb_str = f"{rk}/{n}"
            rgb_ser_str = f"{rs:.4f}"
        print(f"{cid:24s} {o_ok}/{n} SER={o_ser:.4f} -> {n_ok}/{n} SER={n_ser:.4f}   | {rgb_str:>4} {rgb_ser_str}")
        lines.append(
            f"| `{cid}` | {items[0]['payload_bytes']:,} B | {o_ok}/{n} | {o_ser:.4f} | "
            f"**{n_ok}/{n}** ({100*n_ok/n:.0f}%) | [{100*lo:.1f}%, {100*hi:.1f}%] | **{n_ser:.4f}** | {rgb_str} | {rgb_ser_str} |"
        )
        summary.append({"case_id": cid, "n": n, "orig_ok": o_ok, "orig_ser": round(o_ser, 6), "v091_ok_lab": n_ok, "v091_ser_lab": round(n_ser, 6), "ci95": [round(lo, 4), round(hi, 4)]})
    (ROOT / "benchmarks" / "results" / "raw" / "smartphone" / f"{args.out_prefix}_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "benchmarks" / "results" / "raw" / "smartphone" / f"{args.out_prefix}_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
