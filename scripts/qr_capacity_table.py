"""Generate the conventional QR Version 1-40 capacity table.

The block tables are read from segno's constants, which follow ISO/IEC 18004.
Output: benchmarks/datasets/qr_capacity_table.json
"""

from __future__ import annotations

import json
from pathlib import Path

import segno.consts as consts

LEVELS = {1: "L", 0: "M", 3: "Q", 2: "H"}
REMAINDER_BITS = {
    1: 0,
    **{v: 7 for v in range(2, 7)},
    **{v: 0 for v in range(7, 14)},
    **{v: 3 for v in range(14, 21)},
    **{v: 4 for v in range(21, 28)},
    **{v: 3 for v in range(28, 35)},
    **{v: 0 for v in range(35, 41)},
}


def count_bits(version: int, mode: str) -> int:
    if mode == "byte":
        return 8 if version <= 9 else 16
    if mode == "numeric":
        return 10 if version <= 9 else (12 if version <= 26 else 14)
    if mode == "alphanumeric":
        return 9 if version <= 9 else (11 if version <= 26 else 13)
    if mode == "kanji":
        return 8 if version <= 9 else (10 if version <= 26 else 12)
    raise ValueError(mode)


def max_numeric(data_bits: int, version: int) -> int:
    available = data_bits - 4 - count_bits(version, "numeric")
    digits = (available // 10) * 3
    remainder = available % 10
    if remainder >= 7:
        digits += 2
    elif remainder >= 4:
        digits += 1
    return max(0, digits)


def max_alphanumeric(data_bits: int, version: int) -> int:
    available = data_bits - 4 - count_bits(version, "alphanumeric")
    chars = (available // 11) * 2
    if available % 11 >= 6:
        chars += 1
    return max(0, chars)


def build_rows() -> list[dict[str, int]]:
    rows: list[dict[str, int]] = []
    for version in range(1, 41):
        size = 17 + 4 * version
        level_blocks = consts.ECC[version]
        total_codewords = sum(b.num_blocks * b.num_total for b in level_blocks[1])
        data_modules = total_codewords * 8 + REMAINDER_BITS[version]
        row: dict[str, int] = {
            "version": version,
            "size": size,
            "total_codewords": total_codewords,
            "data_modules": data_modules,
            "remainder_bits": REMAINDER_BITS[version],
            "function_modules": size * size - data_modules,
        }
        for key, name in LEVELS.items():
            blocks = level_blocks[key]
            data_codewords = sum(b.num_blocks * b.num_data for b in blocks)
            row[f"data_codewords_{name}"] = data_codewords
            row[f"ec_codewords_{name}"] = total_codewords - data_codewords
            row[f"byte_{name}"] = max(0, (data_codewords * 8 - 4 - count_bits(version, "byte")) // 8)
            row[f"numeric_{name}"] = max_numeric(data_codewords * 8, version)
            row[f"alphanumeric_{name}"] = max_alphanumeric(data_codewords * 8, version)
            row[f"kanji_{name}"] = max(
                0, (data_codewords * 8 - 4 - count_bits(version, "kanji")) // 13
            )
        rows.append(row)
    return rows


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "benchmarks" / "datasets" / "qr_capacity_table.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = build_rows()
    out.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    v40 = rows[-1]
    print(f"wrote {out} ({len(rows)} versions)")
    print(
        "V40: "
        f"byte L/M/Q/H = {v40['byte_L']}/{v40['byte_M']}/{v40['byte_Q']}/{v40['byte_H']}, "
        f"data modules = {v40['data_modules']}, function modules = {v40['function_modules']}"
    )


if __name__ == "__main__":
    main()
