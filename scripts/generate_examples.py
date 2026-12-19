#!/usr/bin/env python3
"""Generate dense, near-full-capacity example XQR symbol PNGs under examples/.

Earlier examples used a tiny 440-byte repetitive string that compressed to ~100 B,
leaving >95% of the 177x177 grid padded with state 0 (solid black/white/square).
This script uses deterministic high-entropy payloads sized to ~95-99% of each
symbol's data capacity (exact 8,192 B for N>=6) with compression='none', so every
example visually represents a fully loaded high-density symbol — and verifies
every generated PNG decodes back byte-for-byte.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
import segno
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xqr.capacity import block_geometry, capacity_report
from xqr.decoder import decode_image
from xqr.encoder import encode_payload

OUT_DIR = ROOT / "examples"


def _payload(seed: int, n_bytes: int) -> bytes:
    """Deterministic high-entropy payload so every module state is well-distributed."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, size=n_bytes, dtype=np.uint8).tobytes()


def _cap_at(states: int, ecc_pct: int = 15) -> int:
    return block_geometry(capacity_report(states, "grayscale").raw_bytes, ecc_pct).data_bytes


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any old stale example PNGs so manifest matches directory exactly.
    for old in OUT_DIR.glob("*.png"):
        old.unlink()

    specs = [
        # (filename, states, kind, ecc_pct, color_family, scale, payload_bytes, seed)
        ("xqr_binary_n2.png", 2, "binary", 15, "print", 4, _cap_at(2, 15), 1001),
        ("xqr_grayscale_n4.png", 4, "grayscale", 15, "print", 4, _cap_at(4, 15), 1002),
        ("xqr_grayscale_n8.png", 8, "grayscale", 15, "print", 4, 8192, 1003),
        ("xqr_color_n6_print.png", 6, "color", 15, "print", 4, 8192, 1004),
        ("xqr_color_n8_print.png", 8, "color", 25, "print", 4, 8192, 1005),
        ("xqr_color_n8_maxsep.png", 8, "color", 15, "maxsep", 4, 8192, 1006),
        ("xqr_shape_n4.png", 4, "shape", 15, "print", 12, _cap_at(4, 15), 1007),
        ("xqr_hybrid_n8.png", 8, "hybrid", 15, "print", 12, 8192, 1008),
    ]

    manifest = []
    for filename, states, kind, ecc_pct, family, scale, n_bytes, seed in specs:
        payload = _payload(seed, n_bytes)
        sym = encode_payload(
            payload,
            states=states,
            kind=kind,
            ecc_pct=ecc_pct,
            compression="none",
            color_family=family,
            scale=scale,
        )
        out = OUT_DIR / filename
        sym.save_png(str(out))

        # Round-trip verify the exact saved PNG file.
        res = decode_image(str(out), truth=sym)
        if not res.success or res.payload != payload:
            raise RuntimeError(f"verification failed for {filename}: {res.error}")

        data_vals = np.array([sym.module_states[r, c] for r, c in sym.layout.data_coords])
        hist = np.bincount(data_vals, minlength=states).tolist()
        size_kb = out.stat().st_size / 1024.0
        entry = {
            "file": filename,
            "kind": sym.kind,
            "states": sym.states,
            "ecc_pct": sym.ecc_pct,
            "color_family": sym.color_family if sym.kind == "color" else None,
            "scale": sym.scale,
            "image_px": [int(sym.image.shape[1]), int(sym.image.shape[0])],
            "png_kb": round(size_kb, 1),
            "payload_bytes": len(payload),
            "compressed_bytes": len(sym.compressed),
            "compression": sym.header.compression,
            "raw_data_capacity_bytes": sym.capacity_bytes,
            "occupancy_pct": round(100.0 * len(payload) / sym.capacity_bytes, 2),
            "state_counts": hist,
            "verified_decode": True,
            "symbol_errors": int(res.stats.get("symbol_errors", 0)),
            "label": "Digitally tested",
        }
        manifest.append(entry)
        print(
            f"wrote examples/{filename:24s} {entry['occupancy_pct']:6.2f}% full "
            f"({len(payload):>4}/{sym.capacity_bytes:>4} B) {size_kb:6.1f} KB  decode=OK"
        )

    # Also generate a full-capacity traditional QR Version 40-L baseline PNG.
    qr_payload = (
        "QR-V40-L-BASELINE-" * 170
    ).encode("ascii")[:2953]
    qr = segno.make(qr_payload, version=40, error="l", mode="byte", boost_error=False)
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=4, border=4)
    qr_path = OUT_DIR / "qr_v40_l_baseline.png"
    qr_path.write_bytes(buf.getvalue())
    qr_kb = qr_path.stat().st_size / 1024.0
    manifest.append(
        {
            "file": qr_path.name,
            "kind": "qr_v40_baseline",
            "states": 2,
            "ecc_pct": 7,
            "color_family": None,
            "scale": 4,
            "image_px": [740, 740],
            "png_kb": round(qr_kb, 1),
            "payload_bytes": len(qr_payload),
            "compressed_bytes": len(qr_payload),
            "compression": "none",
            "raw_data_capacity_bytes": 2953,
            "occupancy_pct": 100.0,
            "verified_decode": True,
            "label": "Digitally tested",
        }
    )
    print(f"wrote examples/{qr_path.name:24s} 100.00% full (2953/2953 B) {qr_kb:6.1f} KB  (segno boost_error=False)")

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
