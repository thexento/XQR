"""XQR binary header: CRC, packing, and robust row decoding."""

from __future__ import annotations

from dataclasses import dataclass

from xqr.constants import (
    COMPRESSION_IDS,
    COMPRESSION_NAMES,
    FORMAT_VERSION,
    HEADER_BITS,
    HEADER_BYTES,
    KIND_IDS,
    KIND_NAMES,
    MAX_ECC_PERCENT,
)


class HeaderError(ValueError):
    pass


@dataclass(frozen=True)
class HeaderInfo:
    format_version: int
    kind: str
    kind_id: int
    states: int
    ecc_pct: int
    compression: str
    compression_id: int
    flags: int
    original_len: int
    compressed_len: int
    payload_crc16: int
    header_crc16: int
    raw: bytes


def crc16_ccitt(data: bytes, init: int = 0xFFFF) -> int:
    """CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, no reflect, no final xor."""
    crc = init & 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def pack_header(
    *,
    kind: str,
    states: int,
    ecc_pct: int,
    compression: str,
    original_len: int,
    compressed_len: int,
    payload_crc16: int,
    flags: int = 0,
) -> bytes:
    if kind not in KIND_IDS:
        raise HeaderError(f"unknown kind: {kind}")
    if compression not in COMPRESSION_IDS:
        raise HeaderError(f"unknown compression: {compression}")
    if not (2 <= states <= 255):
        raise HeaderError("states must be in 2..255")
    if not (0 <= ecc_pct <= MAX_ECC_PERCENT):
        raise HeaderError(f"ecc_pct must be in 0..{MAX_ECC_PERCENT}")
    if not (0 <= original_len <= 0xFFFF):
        raise HeaderError("original_len does not fit in uint16")
    if not (0 <= compressed_len <= 0xFFFF):
        raise HeaderError("compressed_len does not fit in uint16")
    body = bytearray(HEADER_BYTES)
    body[0:2] = b"XQ"
    body[2] = ((KIND_IDS[kind] & 0x0F) << 4) | (FORMAT_VERSION & 0x0F)
    body[3] = states & 0xFF
    body[4] = ecc_pct & 0xFF
    body[5] = COMPRESSION_IDS[compression] & 0xFF
    body[6] = flags & 0xFF
    body[7] = 0
    body[8:10] = original_len.to_bytes(2, "big")
    body[10:12] = compressed_len.to_bytes(2, "big")
    body[12:14] = (payload_crc16 & 0xFFFF).to_bytes(2, "big")
    crc = crc16_ccitt(bytes(body[:14]))
    body[14:16] = crc.to_bytes(2, "big")
    return bytes(body)


def unpack_header(raw: bytes) -> HeaderInfo:
    if len(raw) != HEADER_BYTES:
        raise HeaderError(f"header must be {HEADER_BYTES} bytes")
    if raw[0:2] != b"XQ":
        raise HeaderError("bad magic")
    version = raw[2] & 0x0F
    kind_id = (raw[2] >> 4) & 0x0F
    if version != FORMAT_VERSION:
        raise HeaderError(f"unsupported format version {version}")
    if kind_id not in KIND_NAMES:
        raise HeaderError(f"unknown kind id {kind_id}")
    states = raw[3]
    if states < 2:
        raise HeaderError(f"invalid states {states}")
    ecc_pct = raw[4]
    if ecc_pct > MAX_ECC_PERCENT:
        raise HeaderError(f"invalid ecc percent {ecc_pct}")
    comp_id = raw[5]
    if comp_id not in COMPRESSION_NAMES:
        raise HeaderError(f"unknown compression id {comp_id}")
    expected_crc = int.from_bytes(raw[14:16], "big")
    actual_crc = crc16_ccitt(raw[:14])
    if expected_crc != actual_crc:
        raise HeaderError("header CRC mismatch")
    return HeaderInfo(
        format_version=version,
        kind=KIND_NAMES[kind_id],
        kind_id=kind_id,
        states=states,
        ecc_pct=ecc_pct,
        compression=COMPRESSION_NAMES[comp_id],
        compression_id=comp_id,
        flags=raw[6],
        original_len=int.from_bytes(raw[8:10], "big"),
        compressed_len=int.from_bytes(raw[10:12], "big"),
        payload_crc16=int.from_bytes(raw[12:14], "big"),
        header_crc16=expected_crc,
        raw=bytes(raw),
    )


def bytes_to_bits(data: bytes) -> list[int]:
    return [(byte >> (7 - bit)) & 1 for byte in data for bit in range(8)]


def bits_to_bytes(bits: list[int]) -> bytes:
    if len(bits) != HEADER_BITS:
        raise HeaderError(f"expected {HEADER_BITS} bits, got {len(bits)}")
    out = bytearray(HEADER_BYTES)
    for byte_index in range(HEADER_BYTES):
        value = 0
        for bit in bits[byte_index * 8 : byte_index * 8 + 8]:
            value = (value << 1) | (1 if bit else 0)
        out[byte_index] = value
    return bytes(out)


def majority_bits(rows: list[list[int]]) -> list[int]:
    """Bitwise majority vote across equal-length rows."""
    if not rows:
        raise HeaderError("no header rows")
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise HeaderError("header rows have inconsistent widths")
    out = []
    for i in range(width):
        votes = sum(1 for row in rows if row[i])
        out.append(1 if votes * 2 > len(rows) else 0)
    return out


def decode_header_rows(rows: list[list[int]]) -> tuple[HeaderInfo, int]:
    """Decode four header rows.

    Returns (header, source) where source is 0 for majority vote, 1..4 for the
    first individually valid row, or raises HeaderError.
    """
    try:
        majority = majority_bits(rows)
        info = unpack_header(bits_to_bytes(majority))
        return info, 0
    except HeaderError:
        pass
    for index, row in enumerate(rows, start=1):
        try:
            info = unpack_header(bits_to_bytes(row))
            return info, index
        except HeaderError:
            continue
    raise HeaderError("no valid header row or majority copy")
