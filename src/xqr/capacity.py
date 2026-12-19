"""Capacity accounting, block geometry and interleaving for XQR."""

from __future__ import annotations

import math
from dataclasses import dataclass

from xqr.constants import MAX_DATA_BLOCK, MAX_ECC_PERCENT
from xqr.layout import GridLayout, build_layout
from xqr.symbols.mapping import Packing, capacity_bytes, choose_packing


@dataclass(frozen=True)
class CapacityReport:
    states: int
    kind: str
    n_data_modules: int
    packing_k: int
    packing_bits_per_block: int
    bits_per_symbol: float
    ideal_bits_per_symbol: float
    raw_bits: int
    raw_bytes: int
    leftover_modules: int
    layout_counts: dict[str, int]


@dataclass(frozen=True)
class BlockGeometry:
    total_bytes: int
    ecc_pct: int
    parity_bytes: int
    data_bytes: int
    n_blocks: int
    data_sizes: tuple[int, ...]
    parity_sizes: tuple[int, ...]

    @property
    def block_sizes(self) -> tuple[int, ...]:
        return tuple(d + p for d, p in zip(self.data_sizes, self.parity_sizes))

    @property
    def max_block_size(self) -> int:
        return max(self.block_sizes)


def capacity_report(states: int, kind: str = "grayscale") -> CapacityReport:
    layout = build_layout(states, kind)
    packing = choose_packing(states, layout.n_data)
    blocks = layout.n_data // packing.k
    raw_bits = blocks * packing.bits_per_block
    return CapacityReport(
        states=states,
        kind=kind,
        n_data_modules=layout.n_data,
        packing_k=packing.k,
        packing_bits_per_block=packing.bits_per_block,
        bits_per_symbol=packing.bits_per_block / packing.k,
        ideal_bits_per_symbol=math.log2(states),
        raw_bits=raw_bits,
        raw_bytes=raw_bits // 8,
        leftover_modules=layout.n_data - blocks * packing.k,
        layout_counts=dict(layout.counts),
    )


def total_data_capacity_bytes(layout: GridLayout) -> int:
    """Total bytes available for compressed payload + Reed-Solomon parity."""
    return capacity_bytes(layout.n_data, layout.states)


def block_geometry(total_bytes: int, ecc_pct: int) -> BlockGeometry:
    """Deterministically split T bytes into B data blocks and B parity blocks.

    Parity bytes P = round(T * ecc_pct / 100); data bytes D = T - P.
    """
    if total_bytes < 1:
        raise ValueError("total_bytes must be positive")
    if not (0 <= ecc_pct <= MAX_ECC_PERCENT):
        raise ValueError(f"ecc_pct must be in 0..{MAX_ECC_PERCENT}")
    parity = (total_bytes * ecc_pct + 50) // 100
    data = total_bytes - parity
    if data < 1:
        raise ValueError("ecc_pct leaves no data bytes")
    n_blocks = max(1, math.ceil(data / MAX_DATA_BLOCK))
    # A single block is simpler when parity would otherwise create empty parity blocks.
    dq, dr = divmod(data, n_blocks)
    pq, pr = divmod(parity, n_blocks)
    data_sizes = tuple(dq + (1 if i < dr else 0) for i in range(n_blocks))
    parity_sizes = tuple(pq + (1 if i < pr else 0) for i in range(n_blocks))
    geom = BlockGeometry(
        total_bytes=total_bytes,
        ecc_pct=ecc_pct,
        parity_bytes=parity,
        data_bytes=data,
        n_blocks=n_blocks,
        data_sizes=data_sizes,
        parity_sizes=parity_sizes,
    )
    if geom.max_block_size > 255:
        raise ValueError(f"RS block size {geom.max_block_size} exceeds 255")
    return geom


def interleave_blocks(data_blocks: list[bytes], parity_blocks: list[bytes]) -> bytes:
    """Interleave data bytes first, then parity bytes, block by block."""
    if len(data_blocks) != len(parity_blocks):
        raise ValueError("block count mismatch")
    out = bytearray()
    max_data = max((len(b) for b in data_blocks), default=0)
    for i in range(max_data):
        for block in data_blocks:
            if i < len(block):
                out.append(block[i])
    max_parity = max((len(b) for b in parity_blocks), default=0)
    for i in range(max_parity):
        for block in parity_blocks:
            if i < len(block):
                out.append(block[i])
    return bytes(out)


def interleave_order(geom: BlockGeometry) -> list[tuple[int, bool, int]]:
    """Return stream order as (block_index, is_parity, position_in_block_array)."""
    order: list[tuple[int, bool, int]] = []
    max_data = max(geom.data_sizes)
    for i in range(max_data):
        for block_index, size in enumerate(geom.data_sizes):
            if i < size:
                order.append((block_index, False, i))
    max_parity = max(geom.parity_sizes)
    for i in range(max_parity):
        for block_index, size in enumerate(geom.parity_sizes):
            if i < size:
                order.append((block_index, True, i))
    return order


def deinterleave(stream: bytes, geom: BlockGeometry) -> tuple[list[bytes], list[bytes]]:
    if len(stream) != geom.total_bytes:
        raise ValueError(f"stream is {len(stream)} bytes, expected {geom.total_bytes}")
    data_blocks = [bytearray(size) for size in geom.data_sizes]
    parity_blocks = [bytearray(size) for size in geom.parity_sizes]
    order = interleave_order(geom)
    for byte, (block_index, is_parity, pos) in zip(stream, order):
        if is_parity:
            parity_blocks[block_index][pos] = byte
        else:
            data_blocks[block_index][pos] = byte
    return [bytes(b) for b in data_blocks], [bytes(b) for b in parity_blocks]


def stream_erasure_map(
    geom: BlockGeometry, stream_erasures: set[int]
) -> dict[int, list[int]]:
    """Map erasure positions in the interleaved stream to per-block codeword indices."""
    order = interleave_order(geom)
    out: dict[int, list[int]] = {i: [] for i in range(geom.n_blocks)}
    for stream_pos in sorted(stream_erasures):
        if stream_pos < 0 or stream_pos >= len(order):
            continue
        block_index, is_parity, pos = order[stream_pos]
        codeword_pos = pos if not is_parity else geom.data_sizes[block_index] + pos
        out[block_index].append(codeword_pos)
    return out


def byte_symbol_blocks(n_bytes: int, packing: Packing) -> list[list[int]]:
    """For each byte in the packed stream, list the symbol blocks that carry its bits."""
    b = packing.bits_per_block
    n_blocks = (n_bytes * 8 + b - 1) // b
    out: list[list[int]] = []
    for byte_index in range(n_bytes):
        first_bit = byte_index * 8
        last_bit = first_bit + 7
        first_block = first_bit // b
        last_block = min(last_bit // b, n_blocks - 1)
        out.append(list(range(first_block, last_block + 1)))
    return out
