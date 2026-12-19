#!/usr/bin/env python3
"""Experiment D: geometric shape scale sweep (4..16 px) and degradation sweep."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import bench_shape


def main() -> None:
    rows = bench_shape()
    ok = sum(1 for r in rows if r["success"])
    print(f"Shape sweep [Digitally tested / Simulated]: {ok}/{len(rows)} passed -> benchmarks/results/shape.csv")


if __name__ == "__main__":
    main()
