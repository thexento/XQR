"""Header extraction from rectified module colours."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from xqr.constants import HEADER_BITS
from xqr.encoder.framing import HeaderError, HeaderInfo, bytes_to_bits, decode_header_rows
from xqr.layout import GridLayout


@dataclass
class HeaderDecode:
    info: HeaderInfo
    header_bits: list[int]
    source: int
    method: str
    rows_bits: list[list[int]]


def _otsu_threshold(values: np.ndarray) -> float:
    """Small 1-D Otsu implementation for uint8-ish values."""
    v = np.clip(values.reshape(-1), 0, 255).astype(np.uint8)
    hist = np.bincount(v, minlength=256).astype(np.float64)
    total = hist.sum()
    if total == 0:
        return 127.0
    sum_all = np.dot(np.arange(256), hist)
    weight_bg = 0.0
    sum_bg = 0.0
    best_var = -1.0
    best_t = 127.0
    for t in range(256):
        weight_bg += hist[t]
        if weight_bg == 0:
            continue
        weight_fg = total - weight_bg
        if weight_fg == 0:
            break
        sum_bg += t * hist[t]
        mean_bg = sum_bg / weight_bg
        mean_fg = (sum_all - sum_bg) / weight_fg
        var = weight_bg * weight_fg * (mean_bg - mean_fg) ** 2
        if var > best_var:
            best_var = var
            best_t = float(t)
    return best_t + 0.5


def read_header_from_rgb(
    module_rgb: np.ndarray,
    layout: GridLayout,
) -> HeaderDecode:
    """Threshold the four header rows and decode the 16-byte header."""
    nrows = len(layout.header_coords)
    vals = np.empty((nrows, HEADER_BITS), dtype=np.float32)
    for row_index, coords in enumerate(layout.header_coords):
        for bit_index, (r, c) in enumerate(coords):
            vals[row_index, bit_index] = module_rgb[r, c].mean()

    attempts: list[tuple[str, list[list[int]]]] = []

    # Global percentile threshold.
    lo, hi = np.percentile(vals, [10, 90])
    thr = float((lo + hi) * 0.5)
    attempts.append((f"global-midpoint({thr:.1f})", [[1 if v < thr else 0 for v in row] for row in vals]))

    # Per-row midpoint threshold.
    rows_bits = []
    for row in vals:
        rlo, rhi = np.percentile(row, [15, 85])
        rt = float((rlo + rhi) * 0.5)
        rows_bits.append([1 if v < rt else 0 for v in row])
    attempts.append(("per-row-midpoint", rows_bits))

    # 1-D Otsu over the whole header block.
    otsu = _otsu_threshold(vals)
    attempts.append((f"otsu({otsu:.1f})", [[1 if v < otsu else 0 for v in row] for row in vals]))

    # Fixed thresholds.
    for fixed in (100.0, 127.0, 155.0):
        attempts.append((f"fixed({fixed:.0f})", [[1 if v < fixed else 0 for v in row] for row in vals]))

    # Per-row Otsu threshold.
    rows_bits = []
    for row in vals:
        ot = _otsu_threshold(row)
        rows_bits.append([1 if v < ot else 0 for v in row])
    attempts.append(("per-row-otsu", rows_bits))

    last_error: Exception | None = None
    for method, rows in attempts:
        try:
            info, source = decode_header_rows(rows)
            return HeaderDecode(
                info=info,
                header_bits=bytes_to_bits(info.raw),
                source=source,
                method=method,
                rows_bits=rows,
            )
        except HeaderError as exc:
            last_error = exc
            continue
    raise HeaderError(f"header decode failed for all thresholds: {last_error}")
