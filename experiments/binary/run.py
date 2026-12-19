#!/usr/bin/env python3
"""Binary XQR (N=2) and traditional QR V40 baseline experiment."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from run_benchmarks import bench_qr_baseline
from xqr.capacity import block_geometry, capacity_report


def main() -> None:
    rep = capacity_report(2, "binary")
    g15 = block_geometry(rep.raw_bytes, 15)
    print(f"XQR binary N=2 [Theoretical]: M={rep.n_data_modules}, raw={rep.raw_bytes} B, @15% ECC={g15.data_bytes} B")
    rows = bench_qr_baseline()
    ok = sum(1 for r in rows if r["success"])
    print(f"QR V40 baseline (segno + zbarimg): {ok}/{len(rows)} passed -> benchmarks/results/qr_baseline.csv")


if __name__ == "__main__":
    main()
