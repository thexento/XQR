#!/usr/bin/env python3
"""Experiment C: colour palette (print vs maxsep) & classifier (LAB vs RGB) sweep."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import bench_color


def main() -> None:
    rows = bench_color()
    ok = sum(1 for r in rows if r["success"])
    print(f"Colour sweep [Digitally tested / Simulated]: {ok}/{len(rows)} passed -> benchmarks/results/color.csv")


if __name__ == "__main__":
    main()
