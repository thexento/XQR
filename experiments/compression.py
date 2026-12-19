#!/usr/bin/env python3
"""Experiment A: compression codecs across representative datasets."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import bench_compression


def main() -> None:
    rows = bench_compression()
    print(f"Compression sweep [Digitally tested]: {len(rows)} measurements -> benchmarks/results/compression.csv")


if __name__ == "__main__":
    main()
