"""Unit tests for geometric shape symbols and vectorized features."""

from __future__ import annotations

import numpy as np
import pytest

from xqr.symbols.shapes import (
    SHAPE_NAMES,
    extract_shape_features,
    extract_shape_features_batch,
    render_shape_patch,
    shape_names,
)


def test_shape_names():
    assert SHAPE_NAMES == ("square", "circle", "triangle", "diamond")
    assert shape_names(3) == ("square", "circle", "triangle")
    with pytest.raises(ValueError):
        shape_names(5)


def test_extract_shape_features_blank_patch():
    blank = np.full((24, 24, 3), 255, dtype=np.uint8)
    assert np.all(extract_shape_features(blank) == 0.0)
    assert np.all(extract_shape_features_batch(blank[None, ...]) == 0.0)


@pytest.mark.parametrize("size", [12, 24, 48])
def test_shapes_are_mutually_distinct(size):
    patches = np.stack([render_shape_patch(s, size) for s in range(4)], axis=0)
    feats = extract_shape_features_batch(patches)
    assert feats.shape == (4, 20)
    for i in range(4):
        for j in range(i + 1, 4):
            dist = float(np.linalg.norm(feats[i] - feats[j]))
            assert dist > 0.05, f"shapes {i} and {j} too close at size {size}: {dist}"
