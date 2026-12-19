#!/usr/bin/env python3
"""Experiment E: hybrid (shape x 2 foreground tones, N=4/6/8) sweep."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import bench_hybrid


def main() -> None:
    rows = bench_hybrid()
    ok = sum(1 for r in rows if r["success"])
    print(f"Hybrid sweep [Digitally tested / Simulated]: {ok}/{len(rows)} passed -> benchmarks/results/hybrid.csv")


if __name__ == "__main__":
    main()
