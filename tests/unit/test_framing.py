"""Unit tests for XQR binary header framing and CRC-16."""

from __future__ import annotations

import pytest

from xqr.encoder.framing import (
    HeaderError,
    bits_to_bytes,
    bytes_to_bits,
    crc16_ccitt,
    decode_header_rows,
    majority_bits,
    pack_header,
    unpack_header,
)


def test_crc16_ccitt_known_vector():
    assert crc16_ccitt(b"123456789") == 0x29B1


def test_header_pack_unpack_roundtrip():
    raw = pack_header(
        kind="color",
        states=8,
        ecc_pct=15,
        compression="zstd",
        original_len=8192,
        compressed_len=4096,
        payload_crc16=0xBEEF,
        flags=0,
    )
    assert len(raw) == 16
    assert raw[:2] == b"XQ"
    info = unpack_header(raw)
    assert info.format_version == 1
    assert info.kind == "color"
    assert info.states == 8
    assert info.ecc_pct == 15
    assert info.compression == "zstd"
    assert info.original_len == 8192
    assert info.compressed_len == 4096
    assert info.payload_crc16 == 0xBEEF
    assert info.raw == raw


def test_header_rejects_corrupt_fields():
    raw = bytearray(
        pack_header(
            kind="grayscale",
            states=4,
            ecc_pct=15,
            compression="none",
            original_len=100,
            compressed_len=100,
            payload_crc16=0x1234,
        )
    )
    # Bad magic
    bad_magic = bytearray(raw)
    bad_magic[0] = ord("Z")
    with pytest.raises(HeaderError):
        unpack_header(bytes(bad_magic))

    # Bad CRC
    bad_crc = bytearray(raw)
    bad_crc[8] ^= 0x01
    with pytest.raises(HeaderError):
        unpack_header(bytes(bad_crc))

    # Bad version (recompute CRC to hit version check)
    bad_ver = bytearray(raw)
    bad_ver[2] = (bad_ver[2] & 0xF0) | 0x0F
    bad_ver[14:16] = crc16_ccitt(bytes(bad_ver[:14])).to_bytes(2, "big")
    with pytest.raises(HeaderError):
        unpack_header(bytes(bad_ver))

    # Too short
    with pytest.raises(HeaderError):
        unpack_header(bytes(raw[:10]))


def test_majority_and_row_fallback():
    raw = pack_header(
        kind="grayscale",
        states=6,
        ecc_pct=20,
        compression="brotli",
        original_len=5000,
        compressed_len=1234,
        payload_crc16=0xCAFE,
    )
    bits = bytes_to_bits(raw)
    assert bits_to_bytes(bits) == raw

    # One corrupted row -> majority recovers (source == 0)
    corrupted = list(bits)
    for i in range(0, 128, 7):
        corrupted[i] ^= 1
    rows = [corrupted, list(bits), list(bits), list(bits)]
    info, src = decode_header_rows(rows)
    assert src == 0
    assert info.states == 6

    # Three rows corrupted differently -> row 4 individually valid (source == 4)
    c1 = [b ^ 1 for b in bits]
    c2 = list(bits)
    c2[0] ^= 1
    c2[1] ^= 1
    c3 = [b ^ 1 for b in bits]
    info2, src2 = decode_header_rows([c1, c2, c3, list(bits)])
    assert src2 == 4
    assert info2.compression == "brotli"

    # All corrupted -> raises
    with pytest.raises(HeaderError):
        decode_header_rows([c1, c2, c3, c1])


def test_majority_bits_inconsistent_widths():
    with pytest.raises(HeaderError):
        majority_bits([[0, 1], [0]])
