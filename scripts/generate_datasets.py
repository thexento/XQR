#!/usr/bin/env python3
"""Generate small, deterministic representative payload datasets for XQR benchmarks.

All files are synthesized locally with fixed seeds (no external downloads, no
copyrighted assets) so benchmarks are fully reproducible.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

OUT_DIR = Path(__file__).resolve().parents[1] / "benchmarks" / "datasets" / "payloads"


def _make_text(target: int = 8192) -> bytes:
    paragraphs = [
        "Optical two-dimensional matrix barcodes trade spatial density against imaging robustness. "
        "When every cell carries more than one bit via grayscale intensity, chromaticity, or "
        "geometric contour, the noise margin shrinks and lighting gradients become critical.",
        "Reed-Solomon error correction over GF(256) with interleaved blocks converts burst "
        "damage into spread byte errors, allowing predictable recovery up to half the parity "
        "budget without weakening detection integrity.",
        "In smartphone capture pipelines, lens modulation transfer function, Bayer demosaicing, "
        "JPEG 4:2:0 chroma subsampling, and automatic white balance interact nonlinearly with "
        "high-density multi-state palettes.",
        "An honest feasibility study separates theoretical bit capacity, digitally tested lossless "
        "round-trips, simulated camera degradations, and real physical or smartphone scans.",
    ]
    chunks = []
    idx = 0
    while sum(len(c) for c in chunks) < target:
        chunks.append(f"[{idx:03d}] {paragraphs[idx % len(paragraphs)]}\n\n")
        idx += 1
    return "".join(chunks).encode("utf-8")[:target]


def _make_json(target: int = 8192) -> bytes:
    records = []
    for i in range(80):
        records.append(
            {
                "id": f"sensor-{i:04d}",
                "ts": 1700000000 + i * 60,
                "temp_c": round(21.5 + (i % 7) * 0.35, 2),
                "rh_pct": 45 + (i % 15),
                "status": "ok" if i % 11 else "warn",
                "tags": ["lab", "xqr", "bench"],
            }
        )
    data = json.dumps({"schema": "xqr.telemetry.v1", "records": records}, indent=2).encode("utf-8")
    return data[:target]


def _make_source(target: int = 8192) -> bytes:
    src = Path(__file__).resolve().parents[1] / "src" / "xqr" / "error_correction" / "reedsolomon.py"
    raw = src.read_bytes()
    while len(raw) < target:
        raw += b"\n" + raw
    return raw[:target]


def _make_random(target: int = 8192) -> bytes:
    rng = np.random.default_rng(20261219)
    return rng.integers(0, 256, size=target, dtype=np.uint8).tobytes()


def _make_repeated(target: int = 8192) -> bytes:
    pat = b"XQR-HIGH-DENSITY-BENCHMARK-BLOCK-0123456789ABCDEF\n"
    return (pat * (target // len(pat) + 1))[:target]


def _make_png() -> bytes:
    rng = np.random.default_rng(101)
    arr = np.zeros((96, 96, 3), dtype=np.uint8)
    yy, xx = np.meshgrid(np.arange(96), np.arange(96), indexing="ij")
    arr[..., 0] = (xx * 255 // 95).astype(np.uint8)
    arr[..., 1] = (yy * 255 // 95).astype(np.uint8)
    arr[..., 2] = np.clip(128 + rng.integers(-35, 36, size=(96, 96)), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG", compress_level=9)
    return buf.getvalue()


def _make_jpeg() -> bytes:
    rng = np.random.default_rng(202)
    arr = np.zeros((160, 160, 3), dtype=np.uint8)
    yy, xx = np.meshgrid(np.arange(160), np.arange(160), indexing="ij")
    arr[..., 0] = ((np.sin(xx / 7.0) + 1.0) * 127).astype(np.uint8)
    arr[..., 1] = ((np.cos(yy / 9.0) + 1.0) * 127).astype(np.uint8)
    arr[..., 2] = np.clip(120 + rng.integers(-40, 41, size=(160, 160)), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="JPEG", quality=75)
    return buf.getvalue()


def _make_zip(text_bytes: bytes, json_bytes: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("notes.txt", text_bytes)
        zf.writestr("telemetry.json", json_bytes)
    return buf.getvalue()


def _make_minimal_pdf(text: str) -> bytes:
    """Emit a valid minimal single-page PDF 1.4 document with stream text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = f"BT /F1 10 Tf 50 750 Td ({escaped}) Tj ET\n".encode("latin-1", errors="replace")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def generate_all(out_dir: Path = OUT_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    text_b = _make_text(8192)
    json_b = _make_json(8192)
    files = {
        "sample_text.txt": text_b,
        "sample_json.json": json_b,
        "sample_source.py": _make_source(8192),
        "sample_random_8k.bin": _make_random(8192),
        "sample_repeated_8k.txt": _make_repeated(8192),
        "sample_image.png": _make_png(),
        "sample_photo.jpg": _make_jpeg(),
        "sample_archive.zip": _make_zip(text_b, json_b),
        "sample_doc.pdf": _make_minimal_pdf(
            "XQR Feasibility Research Benchmark Payload. " * 20
        ),
    }
    paths: dict[str, Path] = {}
    for name, content in files.items():
        p = out_dir / name
        p.write_bytes(content)
        paths[name] = p
        print(f"wrote {p.relative_to(out_dir.parents[2])} ({len(content)} bytes)")
    return paths


if __name__ == "__main__":
    generate_all()
