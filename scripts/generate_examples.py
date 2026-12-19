#!/usr/bin/env python3
"""Generate deterministic example XQR symbol PNGs under examples/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xqr.encoder import encode_payload

OUT_DIR = ROOT / "examples"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    text_payload = (
        "XQR Example Symbol — Experimental 177x177 high-density 2D format.\n"
        "Research branch: research/xqr-feasibility\n"
    ).encode("utf-8") * 4

    specs = [
        ("xqr_binary_n2.png", text_payload, dict(states=2, kind="binary", ecc_pct=15, scale=4)),
        ("xqr_grayscale_n4.png", text_payload, dict(states=4, kind="grayscale", ecc_pct=15, scale=4)),
        ("xqr_grayscale_n8.png", text_payload, dict(states=8, kind="grayscale", ecc_pct=15, scale=4)),
        ("xqr_color_n6_print.png", text_payload, dict(states=6, kind="color", ecc_pct=15, color_family="print", scale=4)),
        ("xqr_color_n8_print.png", text_payload, dict(states=8, kind="color", ecc_pct=15, color_family="print", scale=4)),
        ("xqr_color_n8_maxsep.png", text_payload, dict(states=8, kind="color", ecc_pct=15, color_family="maxsep", scale=4)),
        ("xqr_shape_n4.png", text_payload, dict(states=4, kind="shape", ecc_pct=15, scale=12)),
        ("xqr_hybrid_n8.png", text_payload, dict(states=8, kind="hybrid", ecc_pct=15, scale=12)),
    ]

    manifest = []
    for filename, payload, kwargs in specs:
        sym = encode_payload(payload, **kwargs)
        out = OUT_DIR / filename
        sym.save_png(str(out))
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
        }
        manifest.append(entry)
        print(f"wrote examples/{filename} ({entry['image_px'][0]}x{entry['image_px'][1]} px, {size_kb:.1f} KB)")

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
