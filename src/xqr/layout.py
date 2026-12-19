"""XQR grid geometry: function patterns, header, calibration and data modules."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from xqr.constants import (
    ALIGNMENT_CENTERS,
    ALIGNMENT_SIZE,
    CALIBRATION_REPEATS,
    CALIBRATION_ROW0,
    FINDER_ORIGINS,
    FINDER_SIZE,
    GRID_SIZE,
    HEADER_BYTES,
    HEADER_BITS,
    HEADER_COL0,
    HEADER_ROW0,
    HEADER_ROWS,
)

CAT_DATA = 0
CAT_FINDER = 1
CAT_SEPARATOR = 2
CAT_TIMING = 3
CAT_ALIGNMENT = 4
CAT_HEADER = 5
CAT_CALIBRATION = 6
CAT_NAMES = {
    CAT_DATA: "data",
    CAT_FINDER: "finder",
    CAT_SEPARATOR: "separator",
    CAT_TIMING: "timing",
    CAT_ALIGNMENT: "alignment",
    CAT_HEADER: "header",
    CAT_CALIBRATION: "calibration",
}


@dataclass
class GridLayout:
    size: int
    states: int
    kind: str
    category: np.ndarray
    data_coords: list[tuple[int, int]]
    data_index: np.ndarray
    header_coords: list[list[tuple[int, int]]]
    calibration_coords: dict[int, list[tuple[int, int]]]
    known_binary: np.ndarray  # -1 unknown, 0 white, 1 black
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def n_data(self) -> int:
        return len(self.data_coords)

    @property
    def calibration_sequence(self) -> list[tuple[int, int, int]]:
        """Return (row, col, state) for every calibration cell."""
        out = []
        for state, coords in sorted(self.calibration_coords.items()):
            for r, c in coords:
                out.append((r, c, state))
        return out


def _finder_value(dr: int, dc: int) -> int:
    if dr in (0, FINDER_SIZE - 1) or dc in (0, FINDER_SIZE - 1):
        return 1
    if 2 <= dr <= 4 and 2 <= dc <= 4:
        return 1
    return 0


def _alignment_value(dr: int, dc: int) -> int:
    half = ALIGNMENT_SIZE // 2
    if abs(dr) == half or abs(dc) == half:
        return 1
    if dr == 0 and dc == 0:
        return 1
    return 0


def build_layout(states: int, kind: str = "grayscale", size: int = GRID_SIZE) -> GridLayout:
    """Build the deterministic XQR grid layout for the given state count."""
    if size != GRID_SIZE:
        raise ValueError(f"XQR layout is defined for {GRID_SIZE}x{GRID_SIZE}, got {size}")
    if states < 2:
        raise ValueError("states must be >= 2")

    category = np.full((size, size), CAT_DATA, dtype=np.uint8)
    known_binary = np.full((size, size), -1, dtype=np.int8)
    owner = np.full((size, size), -1, dtype=np.int32)  # debug conflict detection
    assigned = np.zeros((size, size), dtype=bool)

    def put(r: int, c: int, cat: int, binary: int = -1, *, allow_overwrite: bool = False) -> None:
        if not (0 <= r < size and 0 <= c < size):
            raise ValueError(f"cell ({r},{c}) outside grid")
        if assigned[r, c] and not allow_overwrite:
            raise ValueError(
                f"layout conflict at ({r},{c}): {CAT_NAMES[int(category[r,c])]} vs {CAT_NAMES[cat]}"
            )
        assigned[r, c] = True
        category[r, c] = cat
        known_binary[r, c] = binary
        owner[r, c] = cat

    # 1. Finder patterns and separators.
    for r0, c0 in FINDER_ORIGINS:
        for dr in range(FINDER_SIZE):
            for dc in range(FINDER_SIZE):
                put(r0 + dr, c0 + dc, CAT_FINDER, _finder_value(dr, dc))
        # Separator: one-module white strip on the two inner sides.
        for dc in range(FINDER_SIZE + 1):
            rr = r0 + FINDER_SIZE if r0 == 0 else r0 - 1
            cc = c0 + dc
            if 0 <= rr < size and 0 <= cc < size:
                put(rr, cc, CAT_SEPARATOR, 0, allow_overwrite=True)
        for dr in range(FINDER_SIZE + 1):
            cc = c0 + FINDER_SIZE if c0 == 0 else c0 - 1
            rr = r0 + dr
            if 0 <= rr < size and 0 <= cc < size:
                put(rr, cc, CAT_SEPARATOR, 0, allow_overwrite=True)

    # 2. Timing patterns (may be overwritten by alignment patterns).
    for c in range(8, size - 8):
        put(6, c, CAT_TIMING, 1 if (c - 8) % 2 == 0 else 0)
    for r in range(8, size - 8):
        put(r, 6, CAT_TIMING, 1 if (r - 8) % 2 == 0 else 0)

    # 3. Sparse alignment patterns.
    half = ALIGNMENT_SIZE // 2
    for cr, cc in ALIGNMENT_CENTERS:
        for dr in range(-half, half + 1):
            for dc in range(-half, half + 1):
                put(
                    cr + dr,
                    cc + dc,
                    CAT_ALIGNMENT,
                    _alignment_value(dr, dc),
                    allow_overwrite=True,
                )

    # 4. Binary header: four rows, each a full 16-byte copy.
    header_coords: list[list[tuple[int, int]]] = []
    for row_offset in range(HEADER_ROWS):
        r = HEADER_ROW0 + row_offset
        coords = [(r, HEADER_COL0 + i) for i in range(HEADER_BITS)]
        header_coords.append(coords)
        for rr, cc in coords:
            put(rr, cc, CAT_HEADER, -1)

    # 5. Calibration strip: two rows, four repeats of every state.
    calibration_coords: dict[int, list[tuple[int, int]]] = {s: [] for s in range(states)}
    for rep in range(CALIBRATION_REPEATS):
        for state in range(states):
            c = HEADER_COL0 + rep * states + state
            for row_offset in range(2):
                r = CALIBRATION_ROW0 + row_offset
                put(r, c, CAT_CALIBRATION, -1)
                calibration_coords[state].append((r, c))

    # 6. Data modules in row-major order.
    data_coords: list[tuple[int, int]] = []
    data_index = np.full((size, size), -1, dtype=np.int32)
    for r in range(size):
        for c in range(size):
            if not assigned[r, c]:
                data_index[r, c] = len(data_coords)
                data_coords.append((r, c))

    counts = {
        CAT_NAMES[cat]: int(np.count_nonzero(category == cat))
        for cat in range(CAT_CALIBRATION + 1)
    }
    return GridLayout(
        size=size,
        states=states,
        kind=kind,
        category=category,
        data_coords=data_coords,
        data_index=data_index,
        header_coords=header_coords,
        calibration_coords=calibration_coords,
        known_binary=known_binary,
        counts=counts,
    )


def known_binary_value_at(layout: GridLayout, r: int, c: int, header_bits: list[int] | None = None) -> int | None:
    """Return the known black/white value of a module, if it is a reference module."""
    cat = int(layout.category[r, c])
    if cat in (CAT_FINDER, CAT_SEPARATOR, CAT_TIMING, CAT_ALIGNMENT):
        return int(layout.known_binary[r, c])
    if cat == CAT_HEADER and header_bits is not None:
        for row_offset, coords in enumerate(layout.header_coords):
            if r == HEADER_ROW0 + row_offset and HEADER_COL0 <= c < HEADER_COL0 + HEADER_BITS:
                return int(header_bits[c - HEADER_COL0])
    return None
