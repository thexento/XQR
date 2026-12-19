#!/usr/bin/env python3
"""8 KiB (8,192 B) incompressible and compressible stress test."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import bench_stress_8kb


def main() -> None:
    rows = bench_stress_8kb()
    ok = sum(1 for r in rows if r["success"])
    print(f"8 KiB stress test [Digitally tested / Simulated]: {ok}/{len(rows)} passed -> benchmarks/results/stress_8kb.csv")


if __name__ == "__main__":
    main()
