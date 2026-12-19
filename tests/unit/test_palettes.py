"""Unit tests for binary, grayscale, and colour palettes."""

from __future__ import annotations

import pytest

from xqr.symbols.palettes import (
    SUPPORTED_COLOR_STATES,
    color_palette,
    grayscale_palette,
    palette_info,
    rgb_to_lab,
)


def test_grayscale_palettes():
    assert grayscale_palette(2) == [(0, 0, 0), (255, 255, 255)]
    g4 = grayscale_palette(4)
    assert g4 == [(0, 0, 0), (85, 85, 85), (170, 170, 170), (255, 255, 255)]
    for n in (2, 3, 4, 5, 6, 7, 8, 16):
        pal = grayscale_palette(n)
        assert len(pal) == n
        assert len(set(pal)) == n
        info = palette_info("grayscale", n)
        assert info.min_delta_e > 0


@pytest.mark.parametrize("family", ["print", "maxsep"])
@pytest.mark.parametrize("states", SUPPORTED_COLOR_STATES)
def test_color_palettes_distinct_in_lab(family, states):
    pal = color_palette(states, family=family)
    assert len(pal) == states
    assert len(set(pal)) == states
    info = palette_info("color", states, color_family=family)
    assert info.min_delta_e > 15.0  # well-separated in CIELAB


def test_default_family_is_print():
    assert color_palette(4) == color_palette(4, "print")
    lab = rgb_to_lab((255, 255, 255))
    assert lab[0] > 99.0
