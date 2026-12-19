"""XQR encoder: compression, framing, RS interleaving, packing and rendering."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from xqr.capacity import (
    BlockGeometry,
    block_geometry,
    interleave_blocks,
    total_data_capacity_bytes,
)
from xqr.compression.codecs import available_codecs, best_compression, compress
from xqr.constants import (
    COMPRESSION_NAMES,
    GRID_SIZE,
    HEADER_BITS,
    HEADER_COL0,
    HEADER_ROW0,
    HYBRID_TONES,
    KIND_BINARY,
    KIND_COLOR,
    KIND_GRAYSCALE,
    KIND_HYBRID,
    KIND_IDS,
    KIND_SHAPE,
    QUIET_ZONE,
)
from xqr.encoder.framing import (
    HeaderError,
    HeaderInfo,
    bytes_to_bits,
    crc16_ccitt,
    pack_header,
    unpack_header,
)
from xqr.error_correction.reedsolomon import rs_encode
from xqr.layout import (
    CAT_ALIGNMENT,
    CAT_CALIBRATION,
    CAT_DATA,
    CAT_FINDER,
    CAT_HEADER,
    CAT_SEPARATOR,
    CAT_TIMING,
    GridLayout,
    build_layout,
)
from xqr.symbols.mapping import choose_packing, pack_bytes
from xqr.symbols.palettes import palette_for
from xqr.symbols.shapes import draw_shape


class CapacityError(ValueError):
    """Raised when a payload does not fit in the chosen XQR configuration."""


@dataclass
class EncodedSymbol:
    payload: bytes
    compressed: bytes
    header: HeaderInfo
    header_bits: list[int]
    layout: GridLayout
    module_states: np.ndarray  # -1 for function/header, else state index
    data_symbols: list[int]
    image: np.ndarray  # RGB uint8
    scale: int
    quiet_zone: int
    geometry: BlockGeometry
    packing_k: int
    packing_bits_per_block: int
    total_bytes: int
    compression_time_ms: float = 0.0
    encode_time_ms: float = 0.0
    palette: list[tuple[int, int, int]] = field(default_factory=list)
    states: int = 0
    kind: str = ""
    ecc_pct: int = 0
    color_family: str = "print"

    @property
    def capacity_bytes(self) -> int:
        return self.geometry.data_bytes

    @property
    def compression_ratio(self) -> float:
        return len(self.compressed) / len(self.payload) if self.payload else 1.0

    def save_png(self, path: str) -> None:
        Image.fromarray(self.image, mode="RGB").save(path)


def _render_symbol(
    layout: GridLayout,
    module_states: np.ndarray,
    header_bits: list[int],
    kind: str,
    states: int,
    palette: list[tuple[int, int, int]],
    scale: int,
    quiet_zone: int,
) -> np.ndarray:
    size = layout.size
    side = (size + 2 * quiet_zone) * scale
    image = np.full((side, side, 3), 255, dtype=np.uint8)
    offset = quiet_zone * scale
    white = np.array([255, 255, 255], dtype=np.uint8)
    black = np.array([0, 0, 0], dtype=np.uint8)
    header_grid: dict[tuple[int, int], int] = {}
    for row_offset in range(len(layout.header_coords)):
        for bit_index, (r, c) in enumerate(layout.header_coords[row_offset]):
            header_grid[(r, c)] = int(header_bits[bit_index])

    for r in range(size):
        y0 = offset + r * scale
        for c in range(size):
            cat = int(layout.category[r, c])
            x0 = offset + c * scale
            if cat in (CAT_FINDER, CAT_SEPARATOR, CAT_TIMING, CAT_ALIGNMENT):
                value = int(layout.known_binary[r, c])
                color = black if value == 1 else white
                image[y0 : y0 + scale, x0 : x0 + scale] = color
            elif cat == CAT_HEADER:
                value = header_grid.get((r, c), 0)
                color = black if value == 1 else white
                image[y0 : y0 + scale, x0 : x0 + scale] = color
            elif cat in (CAT_CALIBRATION, CAT_DATA):
                state = int(module_states[r, c])
                if state < 0:
                    raise ValueError(f"unassigned data/calibration state at ({r},{c})")
                if kind == KIND_SHAPE:
                    # Cell stays white; draw the black geometric symbol.
                    draw_shape(image, state, x0, y0, scale)
                elif kind == KIND_HYBRID:
                    # Hybrid: shape index = state // 2, foreground tone = state % 2.
                    draw_shape(image, state // 2, x0, y0, scale, color=HYBRID_TONES[state % 2])
                else:
                    image[y0 : y0 + scale, x0 : x0 + scale] = palette[state]
            else:
                raise ValueError(f"unexpected category {cat}")
    return image


def encode_payload(
    payload: bytes,
    *,
    states: int = 4,
    kind: str = "grayscale",
    ecc_pct: int = 15,
    compression: str = "auto",
    color_family: str = "print",
    scale: int = 8,
    quiet_zone: int = QUIET_ZONE,
    check_header: bool = True,
) -> EncodedSymbol:
    """Encode `payload` into an XQR symbol image and metadata."""
    t0 = time.perf_counter()
    if not isinstance(payload, (bytes, bytearray)):
        raise TypeError("payload must be bytes")
    payload = bytes(payload)
    if kind == KIND_BINARY and states != 2:
        raise ValueError("binary kind requires exactly 2 states")
    if kind in (KIND_GRAYSCALE, KIND_COLOR) and states < 2:
        raise ValueError("states must be >= 2")
    if kind == KIND_SHAPE and not (2 <= states <= 4):
        raise ValueError("shape kind supports 2..4 states")
    if kind == KIND_HYBRID and states not in (4, 6, 8):
        raise ValueError("hybrid kind supports 4, 6, or 8 states (2..4 shapes x 2 tones)")
    if kind not in (KIND_BINARY, KIND_GRAYSCALE, KIND_COLOR, KIND_SHAPE, KIND_HYBRID):
        raise ValueError(f"unknown kind: {kind}")
    if len(payload) > 0xFFFF:
        raise CapacityError("payload length exceeds 65,535-byte header field")
    if scale < 1:
        raise ValueError("scale must be >= 1")

    layout = build_layout(states, kind)
    total_bytes = total_data_capacity_bytes(layout)
    geometry = block_geometry(total_bytes, ecc_pct)
    data_capacity = geometry.data_bytes

    # Compression.
    t_comp = time.perf_counter()
    if compression == "auto":
        codec_id, compressed = best_compression(payload, available_codecs())
    else:
        if compression not in COMPRESSION_NAMES.values():
            raise ValueError(f"unknown compression: {compression}")
        codec_id = {v: k for k, v in COMPRESSION_NAMES.items()}[compression]
        compressed = compress(payload, codec_id)
    compression_time_ms = (time.perf_counter() - t_comp) * 1000.0
    if len(compressed) > data_capacity:
        raise CapacityError(
            f"payload {len(payload)} B compressed to {len(compressed)} B with "
            f"{COMPRESSION_NAMES[codec_id]}; capacity is {data_capacity} B "
            f"(states={states}, kind={kind}, ecc_pct={ecc_pct})"
        )
    if len(compressed) > 0xFFFF:
        raise CapacityError("compressed length exceeds 65,535-byte header field")

    header_bytes = pack_header(
        kind=kind,
        states=states,
        ecc_pct=ecc_pct,
        compression=COMPRESSION_NAMES[codec_id],
        original_len=len(payload),
        compressed_len=len(compressed),
        payload_crc16=crc16_ccitt(payload),
    )
    header_info = unpack_header(header_bytes) if check_header else HeaderInfo(
        format_version=1,
        kind=kind,
        kind_id=KIND_IDS[kind],
        states=states,
        ecc_pct=ecc_pct,
        compression=COMPRESSION_NAMES[codec_id],
        compression_id=codec_id,
        flags=0,
        original_len=len(payload),
        compressed_len=len(compressed),
        payload_crc16=crc16_ccitt(payload),
        header_crc16=crc16_ccitt(header_bytes[:14]),
        raw=header_bytes,
    )
    header_bits = bytes_to_bits(header_bytes)

    # Pad compressed data to the exact data-codeword capacity and RS-encode.
    padded = compressed + bytes(data_capacity - len(compressed))
    data_blocks: list[bytes] = []
    parity_blocks: list[bytes] = []
    offset = 0
    for data_size, parity_size in zip(geometry.data_sizes, geometry.parity_sizes):
        block = padded[offset : offset + data_size]
        offset += data_size
        data_blocks.append(block)
        parity_blocks.append(rs_encode(block, parity_size))
    stream = interleave_blocks(data_blocks, parity_blocks)
    if len(stream) != total_bytes:
        raise AssertionError(f"interleaved stream {len(stream)} != total {total_bytes}")

    packing = choose_packing(states, layout.n_data)
    data_symbols = pack_bytes(stream, layout.n_data, states)
    if len(data_symbols) != layout.n_data:
        raise AssertionError("packing produced wrong symbol count")

    module_states = np.full((GRID_SIZE, GRID_SIZE), -1, dtype=np.int16)
    for (r, c), state in zip(layout.data_coords, data_symbols):
        module_states[r, c] = state
    for state, coords in layout.calibration_coords.items():
        for r, c in coords:
            module_states[r, c] = state

    palette = palette_for(kind, states, color_family)
    image = _render_symbol(
        layout, module_states, header_bits, kind, states, palette, scale, quiet_zone
    )
    encode_time_ms = (time.perf_counter() - t0) * 1000.0
    return EncodedSymbol(
        payload=payload,
        compressed=compressed,
        header=header_info,
        header_bits=header_bits,
        layout=layout,
        module_states=module_states,
        data_symbols=data_symbols,
        image=image,
        scale=scale,
        quiet_zone=quiet_zone,
        geometry=geometry,
        packing_k=packing.k,
        packing_bits_per_block=packing.bits_per_block,
        total_bytes=total_bytes,
        compression_time_ms=compression_time_ms,
        encode_time_ms=encode_time_ms,
        palette=palette,
        states=states,
        kind=kind,
        ecc_pct=ecc_pct,
        color_family=color_family,
    )
