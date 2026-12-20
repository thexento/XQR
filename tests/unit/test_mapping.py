"""Unit tests for exact block symbol packing."""

from __future__ import annotations

import math
import random

import pytest

from xqr.capacity import capacity_report
from xqr.symbols.mapping import (
    best_packing,
    capacity_bytes,
    choose_packing,
    pack_bytes,
    unpack_bytes,
)

# Exact headline capacity table for the 177x177 XQR layout.
EXPECTED_TABLE = {
    2: (30147, (1, 1), 3768),
    3: (30139, (12, 19), 5963),
    4: (30131, (1, 2), 7532),
    5: (30123, (28, 65), 8734),
    6: (30115, (12, 31), 9722),
    7: (30107, (31, 87), 10559),
    8: (30099, (1, 3), 11287),
    16: (30035, (1, 4), 15017),
}


@pytest.mark.parametrize("states,expected", EXPECTED_TABLE.items())
def test_capacity_table_matches_exact_values(states, expected):
    exp_m, (exp_k, exp_b), exp_bytes = expected
    rep = capacity_report(states, "grayscale")
    assert rep.n_data_modules == exp_m
    assert (rep.packing_k, rep.packing_bits_per_block) == (exp_k, exp_b)
    assert rep.raw_bytes == exp_bytes
    assert rep.bits_per_symbol <= math.log2(states) + 1e-12
    assert (states**exp_k) >= (1 << exp_b)


@pytest.mark.parametrize("states", [2, 3, 4, 5, 6, 7, 8, 16])
def test_pack_unpack_roundtrip(states):
    rng = random.Random(100 + states)
    n_modules = 1000
    cap = capacity_bytes(n_modules, states)
    packing = choose_packing(states, n_modules)
    for length in (0, 1, 7, 17, cap // 2, cap):
        data = bytes(rng.randrange(256) for _ in range(length))
        symbols = pack_bytes(data, n_modules, states)
        assert len(symbols) == n_modules
        assert all(0 <= s < states for s in symbols)
        # Unused trailing symbols are zero-filled.
        used_blocks = (length * 8 + packing.bits_per_block - 1) // packing.bits_per_block if length else 0
        assert all(s == 0 for s in symbols[used_blocks * packing.k :])
        recovered, block_vals = unpack_bytes(symbols, length, packing)
        assert recovered == data
        assert all(0 <= v < (1 << packing.bits_per_block) for v in block_vals)


def test_pack_overflow_raises():
    n_modules = 200
    cap = capacity_bytes(n_modules, 5)
    with pytest.raises(ValueError):
        pack_bytes(bytes(cap + 1), n_modules, 5)


def test_best_packing_bounds():
    for states in range(2, 17):
        p = best_packing(states)
        assert p.bits_per_symbol <= math.log2(states) + 1e-12
    with pytest.raises(ValueError):
        best_packing(1)
