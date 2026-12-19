"""Unit tests for capacity geometry and interleaving."""

from __future__ import annotations

import pytest

from xqr.capacity import (
    block_geometry,
    byte_symbol_blocks,
    deinterleave,
    interleave_blocks,
    interleave_order,
    stream_erasure_map,
)
from xqr.symbols.mapping import choose_packing


@pytest.mark.parametrize("total_bytes", [100, 1000, 3768, 7532, 9722, 11287, 15017])
@pytest.mark.parametrize("ecc_pct", [0, 10, 15, 25, 35, 50])
def test_block_geometry_invariants(total_bytes, ecc_pct):
    g = block_geometry(total_bytes, ecc_pct)
    assert g.data_bytes + g.parity_bytes == total_bytes
    assert sum(g.data_sizes) == g.data_bytes
    assert sum(g.parity_sizes) == g.parity_bytes
    assert max(g.data_sizes) - min(g.data_sizes) <= 1
    assert max(g.parity_sizes) - min(g.parity_sizes) <= 1
    assert g.max_block_size <= 255
    assert len(interleave_order(g)) == total_bytes


def test_interleave_deinterleave_roundtrip():
    g = block_geometry(9722, 15)
    data_blocks = [bytes([(b + i) & 0xFF for i in range(s)]) for b, s in enumerate(g.data_sizes)]
    parity_blocks = [bytes([(b * 3 + i) & 0xFF for i in range(s)]) for b, s in enumerate(g.parity_sizes)]
    stream = interleave_blocks(data_blocks, parity_blocks)
    assert len(stream) == g.total_bytes
    d_out, p_out = deinterleave(stream, g)
    assert d_out == data_blocks
    assert p_out == parity_blocks

    emap = stream_erasure_map(g, {0, 1, g.data_bytes, g.total_bytes - 1})
    assert sum(len(v) for v in emap.values()) == 4


def test_byte_symbol_blocks_coverage():
    packing = choose_packing(6, 30115)
    mapping = byte_symbol_blocks(50, packing)
    assert len(mapping) == 50
    assert all(len(m) >= 1 for m in mapping)
    assert mapping[0][0] == 0
