"""Clean digital encode->decode round-trip tests across kinds, states, and codecs."""

from __future__ import annotations

import os

import pytest

from xqr.capacity import block_geometry, capacity_report
from xqr.decoder import decode_image
from xqr.encoder import CapacityError, encode_payload


@pytest.mark.parametrize(
    "kind,states,scale,color_family",
    [
        ("binary", 2, 4, "print"),
        ("grayscale", 2, 4, "print"),
        ("grayscale", 4, 4, "print"),
        ("grayscale", 8, 4, "print"),
        ("grayscale", 16, 4, "print"),
        ("color", 3, 4, "print"),
        ("color", 4, 4, "print"),
        ("color", 6, 4, "print"),
        ("color", 8, 4, "print"),
        ("color", 4, 4, "maxsep"),
        ("color", 8, 4, "maxsep"),
        ("shape", 2, 8, "print"),
        ("shape", 3, 12, "print"),
        ("shape", 4, 12, "print"),
        ("hybrid", 4, 12, "print"),
        ("hybrid", 6, 12, "print"),
        ("hybrid", 8, 12, "print"),
    ],
)
def test_clean_roundtrip_all_kinds(kind, states, scale, color_family):
    payload = b"XQR round-trip test payload! " * 25
    sym = encode_payload(
        payload,
        states=states,
        kind=kind,
        ecc_pct=15,
        color_family=color_family,
        scale=scale,
    )
    res = decode_image(sym.image, truth=sym)
    assert res.success, f"{kind} N={states} failed: {res.error}"
    assert res.payload == payload
    assert res.header is not None
    assert res.header.kind == kind
    assert res.header.states == states
    assert res.header.ecc_pct == 15


@pytest.mark.parametrize("codec", ["none", "deflate", "zstd", "brotli", "lzma2", "auto"])
def test_clean_roundtrip_all_codecs(codec):
    payload = b'{"xqr":true,"values":[1,2,3,4,5]}\n' * 80
    sym = encode_payload(payload, states=4, kind="grayscale", compression=codec, scale=4)
    res = decode_image(sym.image)
    assert res.success, res.error
    assert res.payload == payload


def test_empty_and_exact_capacity_payloads():
    # Empty payload
    sym_empty = encode_payload(b"", states=4, kind="grayscale", scale=4)
    res_empty = decode_image(sym_empty.image)
    assert res_empty.success, res_empty.error
    assert res_empty.payload == b""

    # Exact incompressible capacity boundary at N=6, ECC=15% (8264 B > 8 KiB)
    rep = capacity_report(6, "color")
    geom = block_geometry(rep.raw_bytes, 15)
    assert geom.data_bytes == 8264
    big = os.urandom(geom.data_bytes)
    sym_big = encode_payload(big, states=6, kind="color", ecc_pct=15, compression="none", scale=4)
    res_big = decode_image(sym_big.image, truth=sym_big)
    assert res_big.success, res_big.error
    assert res_big.payload == big

    # One byte over capacity raises CapacityError
    with pytest.raises(CapacityError):
        encode_payload(bytes(geom.data_bytes + 1), states=6, kind="color", ecc_pct=15, compression="none", scale=4)

    # Exceeds uint16 header limit
    with pytest.raises(CapacityError):
        encode_payload(bytes(70000), states=8, kind="color", ecc_pct=15, scale=4)


def test_png_file_roundtrip(tmp_path):
    payload = os.urandom(4096)
    out = tmp_path / "xqr_color8.png"
    sym = encode_payload(payload, states=8, kind="color", ecc_pct=15, compression="none", scale=4)
    sym.save_png(str(out))
    res = decode_image(str(out), truth=sym)
    assert res.success, res.error
    assert res.payload == payload
