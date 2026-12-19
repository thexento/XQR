"""Compression codecs for XQR payload framing and Experiment A."""

from __future__ import annotations

import lzma
import time
import zlib
from dataclasses import dataclass

from xqr.constants import (
    COMPRESSION_BROTLI,
    COMPRESSION_DEFLATE,
    COMPRESSION_IDS,
    COMPRESSION_LZMA2,
    COMPRESSION_NAMES,
    COMPRESSION_NONE,
    COMPRESSION_ZSTD,
)

try:  # optional at import time, required for zstd experiments
    import zstandard as _zstandard
except Exception:  # pragma: no cover - dependency is in requirements
    _zstandard = None

try:
    import brotli as _brotli
except Exception:  # pragma: no cover
    _brotli = None


class CompressionUnavailable(RuntimeError):
    pass


class DecompressionError(ValueError):
    pass


_LZMA2_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 6}]


def _zstd_compress(data: bytes, level: int = 3) -> bytes:
    if _zstandard is None:
        raise CompressionUnavailable("zstandard is not installed")
    return _zstandard.ZstdCompressor(level=level).compress(data)


def _zstd_decompress(data: bytes, max_output_size: int = 0) -> bytes:
    if _zstandard is None:
        raise CompressionUnavailable("zstandard is not installed")
    return _zstandard.ZstdDecompressor().decompress(data, max_output_size=max_output_size)


def _brotli_compress(data: bytes, quality: int = 6) -> bytes:
    if _brotli is None:
        raise CompressionUnavailable("brotli is not installed")
    return _brotli.compress(data, quality=quality)


def _brotli_decompress(data: bytes) -> bytes:
    if _brotli is None:
        raise CompressionUnavailable("brotli is not installed")
    return _brotli.decompress(data)


def compress(data: bytes, codec: int | str, level: int | None = None) -> bytes:
    """Compress bytes with the named codec."""
    codec_id = codec if isinstance(codec, int) else COMPRESSION_IDS[str(codec).lower()]
    if codec_id == COMPRESSION_NONE:
        return bytes(data)
    if codec_id == COMPRESSION_DEFLATE:
        return zlib.compress(data, 9 if level is None else int(level))
    if codec_id == COMPRESSION_ZSTD:
        return _zstd_compress(data, 3 if level is None else int(level))
    if codec_id == COMPRESSION_BROTLI:
        return _brotli_compress(data, 6 if level is None else int(level))
    if codec_id == COMPRESSION_LZMA2:
        preset = 6 if level is None else int(level)
        filters = [{"id": lzma.FILTER_LZMA2, "preset": preset}]
        return lzma.compress(data, format=lzma.FORMAT_RAW, filters=filters)
    raise ValueError(f"unknown compression codec: {codec}")


def decompress(data: bytes, codec: int | str, expected_len: int | None = None) -> bytes:
    """Decompress bytes and optionally verify the output length."""
    codec_id = codec if isinstance(codec, int) else COMPRESSION_IDS[str(codec).lower()]
    try:
        if codec_id == COMPRESSION_NONE:
            out = bytes(data)
        elif codec_id == COMPRESSION_DEFLATE:
            out = zlib.decompress(data)
        elif codec_id == COMPRESSION_ZSTD:
            if _zstandard is None:
                raise CompressionUnavailable("zstandard is not installed")
            # max_output_size=0 means unknown; frames produced by _zstd_compress
            # carry the content size, so this remains safe for our own data.
            out = _zstd_decompress(data, max_output_size=0)
        elif codec_id == COMPRESSION_BROTLI:
            out = _brotli_decompress(data)
        elif codec_id == COMPRESSION_LZMA2:
            out = lzma.decompress(data, format=lzma.FORMAT_RAW, filters=_LZMA2_FILTERS)
        else:
            raise ValueError(f"unknown compression codec: {codec}")
    except CompressionUnavailable:
        raise
    except Exception as exc:  # normalize codec-specific failures
        raise DecompressionError(f"{COMPRESSION_NAMES.get(codec_id, codec_id)}: {exc}") from exc
    if expected_len is not None and len(out) != expected_len:
        raise DecompressionError(f"expected {expected_len} bytes, got {len(out)}")
    return out


def available_codecs() -> list[int]:
    codecs = [COMPRESSION_NONE, COMPRESSION_DEFLATE]
    if _zstandard is not None:
        codecs.append(COMPRESSION_ZSTD)
    if _brotli is not None:
        codecs.append(COMPRESSION_BROTLI)
    codecs.append(COMPRESSION_LZMA2)
    return codecs


@dataclass(frozen=True)
class CodecMeasurement:
    codec: str
    codec_id: int
    compressed_size: int
    ratio: float
    time_ms: float
    ok: bool


def measure_codecs(data: bytes, codecs: list[int] | None = None) -> list[CodecMeasurement]:
    """Compress `data` with each codec and record size/ratio/time."""
    results: list[CodecMeasurement] = []
    for codec_id in codecs or available_codecs():
        start = time.perf_counter()
        try:
            out = compress(data, codec_id)
            elapsed = (time.perf_counter() - start) * 1000.0
            # Verify round-trip so corrupted codec paths are never reported.
            back = decompress(out, codec_id, len(data))
            ok = back == data
        except Exception:
            elapsed = (time.perf_counter() - start) * 1000.0
            out = b""
            ok = False
        results.append(
            CodecMeasurement(
                codec=COMPRESSION_NAMES[codec_id],
                codec_id=codec_id,
                compressed_size=len(out),
                ratio=(len(out) / len(data)) if data else 1.0,
                time_ms=elapsed,
                ok=ok,
            )
        )
    return results


def best_compression(
    data: bytes,
    codecs: list[int] | None = None,
    *,
    min_savings: int = 0,
) -> tuple[int, bytes]:
    """Return (codec_id, compressed_bytes) for the smallest valid encoding.

    `min_savings` allows preferring `none` when compression does not save enough
    bytes to justify the codec flag (e.g. for very small payloads).
    """
    best_id = COMPRESSION_NONE
    best_bytes = bytes(data)
    for measurement in measure_codecs(data, codecs):
        if not measurement.ok:
            continue
        if measurement.compressed_size < len(best_bytes) - min_savings:
            best_id = measurement.codec_id
            best_bytes = compress(data, measurement.codec_id)
    return best_id, best_bytes
