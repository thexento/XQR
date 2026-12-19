#!/usr/bin/env python3
"""Experiment B: grayscale multi-state degradation sweep (N=2..16)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import bench_grayscale


def main() -> None:
    rows = bench_grayscale()
    ok = sum(1 for r in rows if r["success"])
    print(f"Grayscale sweep [Digitally tested / Simulated]: {ok}/{len(rows)} passed -> benchmarks/results/grayscale.csv")


if __name__ == "__main__":
    main()
