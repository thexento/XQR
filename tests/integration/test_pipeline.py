"""Integration tests for detection, header resilience, surface calibration, and RS erasure safety."""

from __future__ import annotations

import os

import cv2
import numpy as np

from xqr.capacity import block_geometry
from xqr.decoder import decode_image
from xqr.decoder.pipeline import _decode_rs_blocks
from xqr.encoder import encode_payload
from xqr.error_correction.reedsolomon import rs_encode
from xqr.capacity import interleave_blocks


def test_perspective_warp_recovery():
    payload = b"Perspective recovery test! " * 60
    sym = encode_payload(payload, states=4, kind="grayscale", ecc_pct=20, scale=6)
    h, w = sym.image.shape[:2]
    pad = 120
    canvas = np.full((h + 2 * pad, w + 2 * pad, 3), 245, dtype=np.uint8)
    canvas[pad : pad + h, pad : pad + w] = sym.image
    src = np.float32([[pad, pad], [pad + w, pad], [pad + w, pad + h], [pad, pad + h]])
    dst = np.float32([[pad + 35, pad + 18], [pad + w - 22, pad + 42], [pad + w - 12, pad + h - 28], [pad + 20, pad + h - 10]])
    H = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(canvas, H, (canvas.shape[1], canvas.shape[0]), borderValue=(245, 245, 245))
    res = decode_image(warped, truth=sym)
    assert res.success, res.error
    assert res.detection_method == "finder-contours"
    assert res.payload == payload


def test_header_single_row_corruption_recovery():
    payload = b"Header row corruption resilience test." * 20
    sym = encode_payload(payload, states=4, kind="grayscale", ecc_pct=15, scale=4)
    img = sym.image.copy()
    offset = sym.quiet_zone * sym.scale
    # Completely black out header row 0 (row 9, cols 8..135)
    y0 = offset + 9 * sym.scale
    x0 = offset + 8 * sym.scale
    x1 = offset + 136 * sym.scale
    img[y0 : y0 + sym.scale, x0:x1] = 0
    res = decode_image(img)
    assert res.success, res.error
    assert res.payload == payload
    assert res.header_source == 0  # majority vote across remaining 3 rows


def test_illumination_gradient_and_color_cast_recovery():
    payload = os.urandom(3000)
    sym = encode_payload(payload, states=6, kind="color", ecc_pct=20, compression="none", scale=4)
    img = sym.image.astype(np.float32)
    h, w = img.shape[:2]
    yy, xx = np.meshgrid(np.linspace(0.0, 1.0, h), np.linspace(0.0, 1.0, w), indexing="ij")
    gain = 0.65 + 0.35 * (0.6 * xx + 0.4 * yy)
    tint = np.array([1.08, 0.96, 0.88], dtype=np.float32)
    degraded = np.clip(img * gain[..., None] * tint[None, None, :] + 10.0, 0, 255).astype(np.uint8)
    res = decode_image(degraded, truth=sym)
    assert res.success, res.error
    assert res.payload == payload


def test_rs_erasure_does_not_miscorrect_when_low_confidence_is_miscalibrated():
    """Regression test for the miscalibrated-erasure over-erasure bug (completed.md §5.3).

    When confidence values are spuriously low on clean bytes and slightly higher
    on a few real byte errors, the old descending schedule erased ``p_size``
    bytes and silently interpolated a wrong codeword. The hardened ascending
    schedule must decode cleanly with 0 erasures (full error-correction radius).
    """
    geom = block_geometry(1000, 15)
    rng = np.random.default_rng(7)
    data_blocks = [rng.integers(0, 256, size=s, dtype=np.uint8).tobytes() for s in geom.data_sizes]
    parity_blocks = [rs_encode(b, p) for b, p in zip(data_blocks, geom.parity_sizes)]
    clean_stream = bytearray(interleave_blocks(data_blocks, parity_blocks))

    # Inject 2 real errors per block (well inside t = p//2)
    corrupted = bytearray(clean_stream)
    for bi in range(geom.n_blocks):
        corrupted[bi] ^= 0x55
    # Mark ALL positions with spuriously low confidence < 0.35
    # (making the wrong positions appear lowest confidence).
    stream_conf = np.full(geom.total_bytes, 0.10, dtype=np.float32)
    for bi in range(geom.n_blocks):
        stream_conf[bi] = 0.25  # actually corrupted, yet higher than clean bytes

    decoded, rs_stats = _decode_rs_blocks(bytes(corrupted), stream_conf, geom, erasure_threshold=0.35)
    assert rs_stats["failed_blocks"] == 0
    assert rs_stats["total_erasures"] == 0
    assert decoded == b"".join(data_blocks)
