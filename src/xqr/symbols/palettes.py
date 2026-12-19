"""State palettes for binary, grayscale and colour XQR symbols.

Colour palettes were selected from a coarse sRGB candidate grid by maximising the
minimum pairwise CIELAB distance, with black and white fixed as anchor states.
A second, more print-friendly palette family is included for comparison.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from xqr.constants import KIND_BINARY, KIND_COLOR, KIND_GRAYSCALE, KIND_HYBRID, KIND_SHAPE


def grayscale_palette(states: int) -> list[tuple[int, int, int]]:
    if states < 2:
        raise ValueError("states must be >= 2")
    if states == 2:
        return [(0, 0, 0), (255, 255, 255)]
    levels = [round(i * 255 / (states - 1)) for i in range(states)]
    return [(v, v, v) for v in levels]


# Maximum-separation palettes (optimised digital CIELAB distance).
COLOR_PALETTES_MAXSEP: dict[int, list[tuple[int, int, int]]] = {
    2: [(0, 0, 0), (255, 255, 255)],
    3: [(0, 0, 0), (255, 255, 255), (0, 0, 255)],
    4: [(0, 0, 0), (255, 255, 255), (0, 0, 255), (0, 255, 0)],
    5: [(0, 0, 0), (255, 255, 255), (0, 0, 255), (0, 255, 0), (255, 0, 0)],
    6: [(0, 0, 0), (255, 255, 255), (0, 0, 255), (0, 255, 0), (255, 0, 0), (255, 64, 192)],
    7: [
        (0, 0, 0),
        (255, 255, 255),
        (0, 0, 255),
        (0, 255, 0),
        (255, 0, 0),
        (255, 64, 192),
        (255, 192, 0),
    ],
    8: [
        (0, 0, 0),
        (255, 255, 255),
        (0, 0, 255),
        (0, 255, 0),
        (255, 0, 0),
        (255, 64, 192),
        (255, 192, 0),
        (0, 128, 255),
    ],
}

# More conservative palette intended to survive ink/toner gamut limits better.
COLOR_PALETTES_PRINT: dict[int, list[tuple[int, int, int]]] = {
    2: [(0, 0, 0), (255, 255, 255)],
    3: [(0, 0, 0), (255, 255, 255), (0, 0, 255)],
    4: [(0, 0, 0), (255, 255, 255), (220, 40, 40), (40, 70, 200)],
    5: [(0, 0, 0), (255, 255, 255), (220, 40, 40), (30, 160, 70), (40, 70, 200)],
    6: [
        (0, 0, 0),
        (255, 255, 255),
        (220, 40, 40),
        (30, 160, 70),
        (40, 70, 200),
        (240, 200, 40),
    ],
    7: [
        (0, 0, 0),
        (255, 255, 255),
        (220, 40, 40),
        (30, 160, 70),
        (40, 70, 200),
        (240, 200, 40),
        (220, 60, 170),
    ],
    8: [
        (0, 0, 0),
        (255, 255, 255),
        (220, 40, 40),
        (30, 160, 70),
        (40, 70, 200),
        (40, 180, 200),
        (220, 60, 170),
        (240, 205, 40),
    ],
}

SUPPORTED_COLOR_STATES = tuple(sorted(COLOR_PALETTES_MAXSEP))


def color_palette(states: int, family: str = "print") -> list[tuple[int, int, int]]:
    table = COLOR_PALETTES_PRINT if family in ("print", "safe") else COLOR_PALETTES_MAXSEP
    if states not in table:
        raise ValueError(f"no {family} colour palette for {states} states; supported: {sorted(table)}")
    return list(table[states])


def palette_for(kind: str, states: int, color_family: str = "print") -> list[tuple[int, int, int]]:
    if kind in (KIND_BINARY, KIND_GRAYSCALE, KIND_SHAPE, KIND_HYBRID):
        return grayscale_palette(states)
    if kind == KIND_COLOR:
        return color_palette(states, color_family)
    raise ValueError(f"unknown kind: {kind}")


def rgb_to_lab(rgb: np.ndarray | list[tuple[int, int, int]]) -> np.ndarray:
    """Convert sRGB uint8 colour(s) to CIELAB (D65) using OpenCV conventions."""
    import cv2

    arr = np.asarray(rgb, dtype=np.float32)
    single = arr.ndim == 1
    if single:
        arr = arr[None, :]
    arr = arr.reshape(1, -1, 3) / 255.0
    lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB).reshape(-1, 3)
    return lab[0] if single else lab


@dataclass(frozen=True)
class PaletteInfo:
    kind: str
    states: int
    family: str
    colors: list[tuple[int, int, int]]
    min_delta_e: float


def palette_info(kind: str, states: int, color_family: str = "print") -> PaletteInfo:
    colors = palette_for(kind, states, color_family)
    labs = np.asarray(rgb_to_lab(colors), dtype=np.float64)
    if states >= 2:
        diff = labs[:, None, :] - labs[None, :, :]
        dist = np.sqrt(np.sum(diff * diff, axis=2))
        np.fill_diagonal(dist, np.inf)
        min_de = float(dist.min())
    else:
        min_de = 0.0
    return PaletteInfo(kind=kind, states=states, family=color_family, colors=colors, min_delta_e=min_de)
