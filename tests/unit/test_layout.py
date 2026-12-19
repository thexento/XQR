"""Unit tests for the 177x177 XQR grid layout."""

from __future__ import annotations

import numpy as np
import pytest

from xqr.constants import CALIBRATION_ROW0, GRID_SIZE, HEADER_BITS, HEADER_COL0, HEADER_ROW0, HEADER_ROWS
from xqr.layout import (
    CAT_ALIGNMENT,
    CAT_CALIBRATION,
    CAT_DATA,
    CAT_FINDER,
    CAT_HEADER,
    CAT_SEPARATOR,
    CAT_TIMING,
    build_layout,
)


@pytest.mark.parametrize(
    "states,expected_data",
    [(2, 30147), (3, 30139), (4, 30131), (5, 30123), (6, 30115), (7, 30107), (8, 30099), (16, 30035)],
)
def test_layout_exact_counts(states, expected_data):
    layout = build_layout(states, "grayscale")
    assert layout.size == GRID_SIZE
    assert layout.counts["finder"] == 147
    assert layout.counts["separator"] == 45
    assert layout.counts["timing"] == 312
    assert layout.counts["alignment"] == 150
    assert layout.counts["header"] == 512
    assert layout.counts["calibration"] == 8 * states
    assert layout.n_data == expected_data
    assert sum(layout.counts.values()) == GRID_SIZE * GRID_SIZE
    assert len(layout.data_coords) == expected_data


def test_header_and_calibration_geometry():
    layout = build_layout(6, "color")
    assert len(layout.header_coords) == HEADER_ROWS
    for row_idx, coords in enumerate(layout.header_coords):
        assert len(coords) == HEADER_BITS
        for bit_idx, (r, c) in enumerate(coords):
            assert r == HEADER_ROW0 + row_idx
            assert c == HEADER_COL0 + bit_idx
            assert layout.category[r, c] == CAT_HEADER
    for state in range(6):
        coords = layout.calibration_coords[state]
        assert len(coords) == 8  # 2 rows * 4 repeats
        for r, c in coords:
            assert r in (CALIBRATION_ROW0, CALIBRATION_ROW0 + 1)
            assert layout.category[r, c] == CAT_CALIBRATION


def test_known_binary_and_row_major_data():
    layout = build_layout(4, "grayscale")
    assert np.all(layout.known_binary[layout.category == CAT_DATA] == -1)
    assert np.all(layout.known_binary[layout.category == CAT_HEADER] == -1)
    assert np.all(layout.known_binary[layout.category == CAT_CALIBRATION] == -1)
    assert np.all(layout.known_binary[layout.category == CAT_SEPARATOR] == 0)
    assert np.all(layout.known_binary[layout.category == CAT_FINDER] >= 0)
    assert np.all(layout.known_binary[layout.category == CAT_TIMING] >= 0)
    assert np.all(layout.known_binary[layout.category == CAT_ALIGNMENT] >= 0)
    # Row-major ordering invariant
    assert layout.data_coords == sorted(layout.data_coords)
