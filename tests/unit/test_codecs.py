"""Unit tests for XQR compression codecs."""

from __future__ import annotations

import os

import pytest

from xqr.compression.codecs import (
    DecompressionError,
    available_codecs,
    best_compression,
    compress,
    decompress,
    measure_codecs,
)
from xqr.constants import COMPRESSION_IDS, COMPRESSION_NAMES


@pytest.mark.parametrize("codec", ["none", "deflate", "zstd", "brotli", "lzma2"])
def test_codec_roundtrips(codec):
    assert COMPRESSION_IDS[codec] in available_codecs()
    samples = [
        b"",
        b"A",
        b"Hello XQR! " * 200,
        os.urandom(1024),
        bytes(range(256)) * 8,
    ]
    for sample in samples:
        comp = compress(sample, codec)
        out = decompress(comp, codec, expected_len=len(sample))
        assert out == sample


def test_expected_len_mismatch_raises():
    comp = compress(b"short payload", "deflate")
    with pytest.raises(DecompressionError):
        decompress(comp, "deflate", expected_len=999)


def test_best_compression_and_measure():
    repetitive = b'{"key":"value","status":"ok"}\n' * 300
    cid, comp = best_compression(repetitive)
    assert cid in COMPRESSION_NAMES
    assert len(comp) < len(repetitive) // 5
    assert decompress(comp, cid, expected_len=len(repetitive)) == repetitive

    metrics = measure_codecs(repetitive)
    assert len(metrics) >= 5
    assert all(m.ratio > 0 for m in metrics)

    # Random data should prefer "none" (or never inflate beyond raw).
    rand = os.urandom(2048)
    cid_r, comp_r = best_compression(rand)
    assert len(comp_r) <= len(rand)
    assert decompress(comp_r, cid_r, expected_len=len(rand)) == rand
