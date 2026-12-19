"""Symbol packing for arbitrary-size module alphabets.

For an alphabet of N states, a block of k modules carries b = floor(log2(N^k)) bits.
Choosing (k, b) to maximise b/k approaches log2(N) from below while keeping every
codeword exactly representable (no fractional bits are claimed as independent).
"""

from __future__ import annotations

from dataclasses import dataclass

MAX_BLOCK_SYMBOLS = 32


@dataclass(frozen=True)
class Packing:
    states: int
    k: int
    bits_per_block: int

    @property
    def bits_per_symbol(self) -> float:
        return self.bits_per_block / self.k

    @property
    def states_per_block(self) -> int:
        return self.states**self.k


def best_packing(states: int, max_k: int = MAX_BLOCK_SYMBOLS) -> Packing:
    """Return the exact block packing with the highest arithmetic rate b/k."""
    if states < 2:
        raise ValueError("states must be >= 2")
    if states > 256:
        raise ValueError("states must be <= 256")
    best: Packing | None = None
    for k in range(1, max_k + 1):
        b = (states**k).bit_length() - 1
        if b <= 0:
            continue
        candidate = Packing(states=states, k=k, bits_per_block=b)
        if best is None or candidate.bits_per_symbol > best.bits_per_symbol:
            best = candidate
        elif candidate.bits_per_symbol == best.bits_per_symbol and k < best.k:
            best = candidate
    assert best is not None
    return best


def choose_packing(states: int, n_modules: int, max_k: int = MAX_BLOCK_SYMBOLS) -> Packing:
    """Choose the block packing that maximises whole payload bytes in `n_modules`."""
    if n_modules < 1:
        raise ValueError("n_modules must be positive")
    if states < 2:
        raise ValueError("states must be >= 2")
    best: Packing | None = None
    best_bytes = -1
    for k in range(1, min(max_k, n_modules) + 1):
        b = (states**k).bit_length() - 1
        if b <= 0:
            continue
        blocks = n_modules // k
        capacity = (blocks * b) // 8
        candidate = Packing(states=states, k=k, bits_per_block=b)
        if capacity > best_bytes or (
            capacity == best_bytes and best is not None and candidate.bits_per_symbol > best.bits_per_symbol
        ):
            best = candidate
            best_bytes = capacity
    assert best is not None
    return best


def capacity_bytes(n_modules: int, states: int, max_k: int = MAX_BLOCK_SYMBOLS) -> int:
    """Number of whole bytes that can be stored in `n_modules` modules of N states."""
    packing = choose_packing(states, n_modules, max_k=max_k)
    return ((n_modules // packing.k) * packing.bits_per_block) // 8


def _bytes_to_bits(data: bytes) -> int:
    return int.from_bytes(data, "big") if data else 0


def pack_bytes(data: bytes, n_modules: int, states: int, max_k: int = MAX_BLOCK_SYMBOLS) -> list[int]:
    """Pack `data` into exactly `n_modules` symbols (unused symbols are state 0).

    The last used block is padded with zero bits on its low-order side.
    Raises ValueError if the data does not fit.
    """
    packing = choose_packing(states, n_modules, max_k=max_k)
    return pack_bytes_with(data, n_modules, packing)


def pack_bytes_with(data: bytes, n_modules: int, packing: Packing) -> list[int]:
    k = packing.k
    b = packing.bits_per_block
    n_blocks = min(n_modules // k, (len(data) * 8 + b - 1) // b)
    if (len(data) * 8 + b - 1) // b > n_modules // k:
        raise ValueError(
            f"payload of {len(data)} bytes does not fit: need "
            f"{(len(data) * 8 + b - 1) // b} blocks, have {n_modules // k}"
        )
    bits_total = len(data) * 8
    value = _bytes_to_bits(data)
    symbols: list[int] = []
    states = packing.states
    for block_index in range(n_blocks):
        remaining_bits = bits_total - block_index * b
        if remaining_bits >= b:
            chunk = (value >> (remaining_bits - b)) & ((1 << b) - 1)
        else:
            chunk = (value << (b - remaining_bits)) & ((1 << b) - 1)
        block_symbols = [0] * k
        v = chunk
        for pos in range(k - 1, -1, -1):
            v, block_symbols[pos] = divmod(v, states)
        # v must be zero because chunk < 2^b <= N^k.
        symbols.extend(block_symbols)
    if len(symbols) > n_modules:
        raise ValueError("internal packing overflow")
    symbols.extend([0] * (n_modules - len(symbols)))
    return symbols


def unpack_bytes(symbols: list[int], n_bytes: int, packing: Packing) -> tuple[bytes, list[int]]:
    """Unpack exactly `n_bytes` bytes from symbols.

    Returns (data, block_values). A block value >= 2^b indicates a symbol error
    corrupted the block; its low b bits are still returned so downstream ECC can act.
    """
    k = packing.k
    b = packing.bits_per_block
    states = packing.states
    n_blocks = (n_bytes * 8 + b - 1) // b
    if n_blocks * k > len(symbols):
        raise ValueError("not enough symbols")
    bits: list[int] = []
    block_values: list[int] = []
    for block_index in range(n_blocks):
        offset = block_index * k
        v = 0
        for sym in symbols[offset : offset + k]:
            if sym < 0 or sym >= states:
                raise ValueError(f"symbol out of range: {sym}")
            v = v * states + sym
        block_values.append(v)
        if v >= (1 << b):
            v &= (1 << b) - 1
        for shift in range(b - 1, -1, -1):
            bits.append((v >> shift) & 1)
    # Convert the first n_bytes*8 bits to bytes.
    out = bytearray(n_bytes)
    for i in range(n_bytes * 8):
        byte_index = i // 8
        out[byte_index] = (out[byte_index] << 1) | bits[i]
    return bytes(out), block_values


def block_bit_offsets(n_bytes: int, packing: Packing) -> list[tuple[int, int, int]]:
    """Map bit ranges to blocks: returns (block_index, first_bit, last_bit_inclusive)."""
    b = packing.bits_per_block
    n_blocks = (n_bytes * 8 + b - 1) // b
    return [(j, j * b, min((j + 1) * b, n_bytes * 8) - 1) for j in range(n_blocks)]
