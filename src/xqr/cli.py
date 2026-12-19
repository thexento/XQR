"""Command-line interface for XQR (`python -m xqr.cli`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2

from xqr import __version__
from xqr.capacity import block_geometry, capacity_report
from xqr.constants import COMPRESSION_NAMES, KIND_IDS
from xqr.decoder import decode_image
from xqr.decoder.detect import locate_grid
from xqr.decoder.header import read_header_from_rgb
from xqr.decoder.rectify import rectify_and_sample
from xqr.encoder import CapacityError, encode_payload
from xqr.layout import build_layout


def _cmd_version(_args: argparse.Namespace) -> int:
    print(f"xqr {__version__}")
    return 0


def _cmd_capacity(args: argparse.Namespace) -> int:
    states_list = [int(s) for s in args.states.split(",")] if args.states else [2, 3, 4, 5, 6, 7, 8, 16]
    ecc = args.ecc_pct
    rows = []
    for n in states_list:
        rep = capacity_report(n, "grayscale")
        geom = block_geometry(rep.raw_bytes, ecc)
        rows.append(
            {
                "states": n,
                "data_modules": rep.n_data_modules,
                "packing_k": rep.packing_k,
                "packing_b": rep.packing_bits_per_block,
                "bits_per_symbol": round(rep.bits_per_symbol, 4),
                "ideal_bits_per_symbol": round(rep.ideal_bits_per_symbol, 4),
                "raw_bytes": rep.raw_bytes,
                "ecc_pct": ecc,
                "data_bytes": geom.data_bytes,
                "parity_bytes": geom.parity_bytes,
                "rs_blocks": geom.n_blocks,
                "fits_8kb_raw": geom.data_bytes >= 8192,
            }
        )
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"XQR 177x177 theoretical capacity table (ECC {ecc}%, Theoretical):")
    print(f"{'N':>3} {'Modules':>8} {'(k,b)':>8} {'b/sym':>7} {'Raw B':>7} {'Data B':>7} {'Par B':>6} {'Blks':>5} {'8KiB?':>6}")
    for r in rows:
        kb = f"({r['packing_k']},{r['packing_b']})"
        print(
            f"{r['states']:>3} {r['data_modules']:>8} {kb:>8} {r['bits_per_symbol']:>7.4f} "
            f"{r['raw_bytes']:>7} {r['data_bytes']:>7} {r['parity_bytes']:>6} {r['rs_blocks']:>5} "
            f"{'yes' if r['fits_8kb_raw'] else 'no':>6}"
        )
    return 0


def _cmd_encode(args: argparse.Namespace) -> int:
    data = Path(args.input).read_bytes()
    try:
        sym = encode_payload(
            data,
            states=args.states,
            kind=args.kind,
            ecc_pct=args.ecc_pct,
            compression=args.compression,
            color_family=args.color_family,
            scale=args.scale,
            quiet_zone=args.quiet_zone,
        )
    except (CapacityError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    sym.save_png(args.output)
    summary = {
        "output": args.output,
        "kind": sym.kind,
        "states": sym.states,
        "ecc_pct": sym.ecc_pct,
        "compression": sym.header.compression,
        "color_family": sym.color_family,
        "original_bytes": len(sym.payload),
        "compressed_bytes": len(sym.compressed),
        "compression_ratio": round(sym.compression_ratio, 4),
        "data_capacity_bytes": sym.capacity_bytes,
        "total_bytes": sym.total_bytes,
        "parity_bytes": sym.geometry.parity_bytes,
        "n_blocks": sym.geometry.n_blocks,
        "packing": [sym.packing_k, sym.packing_bits_per_block],
        "image_shape": list(sym.image.shape),
        "encode_time_ms": round(sym.encode_time_ms, 2),
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"Encoded {summary['original_bytes']} B -> {summary['compressed_bytes']} B ({summary['compression']}) "
            f"into {args.output} ({sym.image.shape[1]}x{sym.image.shape[0]} px, "
            f"{sym.kind} N={sym.states}, ECC {sym.ecc_pct}%, {sym.encode_time_ms:.1f} ms)"
        )
    return 0


def _cmd_decode(args: argparse.Namespace) -> int:
    res = decode_image(
        args.image,
        module_px=args.module_px,
        shape_module_px=args.shape_module_px,
        color_space=args.color_space,
        erasure_threshold=args.erasure_threshold,
    )
    if args.output and res.success and res.payload is not None:
        Path(args.output).write_bytes(res.payload)
    if args.json:
        print(json.dumps(res.to_dict(), indent=2))
    else:
        if res.success:
            hdr = res.header
            assert hdr is not None and res.payload is not None
            print(
                f"OK: {len(res.payload)} B recovered ({hdr.kind} N={hdr.states}, "
                f"ECC {hdr.ecc_pct}%, {hdr.compression}, {res.decode_time_ms:.1f} ms, "
                f"detect={res.detection_method})"
            )
            if not args.output:
                preview = res.payload[:80]
                try:
                    print(f"Preview: {preview.decode('utf-8')!r}")
                except UnicodeDecodeError:
                    print(f"Preview (hex): {preview.hex()}")
        else:
            print(f"FAILED: {res.error}", file=sys.stderr)
    return 0 if res.success else 1


def _cmd_info(args: argparse.Namespace) -> int:
    bgr = cv2.imread(args.image, cv2.IMREAD_COLOR)
    if bgr is None:
        print(f"error: could not read image {args.image}", file=sys.stderr)
        return 2
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    try:
        corners, det = locate_grid(rgb)
        rg = rectify_and_sample(rgb, corners.corners, module_px=args.module_px)
        hd = read_header_from_rgb(rg.module_rgb, build_layout(2, "grayscale"))
    except Exception as exc:
        print(f"error: could not read header: {exc}", file=sys.stderr)
        return 1
    info = {
        "image": args.image,
        "image_shape": list(rgb.shape),
        "detection_method": corners.method,
        "finder_score": det.score if det else None,
        "header_source": hd.source,
        "header_method": hd.method,
        "header": {
            "format_version": hd.info.format_version,
            "kind": hd.info.kind,
            "states": hd.info.states,
            "ecc_pct": hd.info.ecc_pct,
            "compression": hd.info.compression,
            "flags": hd.info.flags,
            "original_len": hd.info.original_len,
            "compressed_len": hd.info.compressed_len,
            "payload_crc16": f"0x{hd.info.payload_crc16:04X}",
            "header_crc16": f"0x{hd.info.header_crc16:04X}",
        },
    }
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        h = info["header"]
        print(
            f"{args.image}: XQR v{h['format_version']} {h['kind']} N={h['states']} "
            f"ECC={h['ecc_pct']}% comp={h['compression']} orig={h['original_len']} B "
            f"comp_len={h['compressed_len']} B crc={h['payload_crc16']} "
            f"(detect={corners.method}, hdr_src={hd.source})"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m xqr.cli",
        description="XQR experimental 177x177 high-density 2D symbol encoder/decoder.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ver = sub.add_parser("version", help="Print XQR package version.")
    p_ver.set_defaults(func=_cmd_version)

    p_cap = sub.add_parser("capacity", help="Show theoretical XQR capacity table.")
    p_cap.add_argument("--ecc-pct", type=int, default=15, help="ECC percentage (0..50).")
    p_cap.add_argument("--states", type=str, default=None, help="Comma-separated state counts.")
    p_cap.add_argument("--json", action="store_true", help="Output JSON.")
    p_cap.set_defaults(func=_cmd_capacity)

    p_enc = sub.add_parser("encode", help="Encode a binary file into an XQR PNG image.")
    p_enc.add_argument("input", help="Input payload file path.")
    p_enc.add_argument("-o", "--output", required=True, help="Output PNG path.")
    p_enc.add_argument("--kind", choices=sorted(KIND_IDS.keys()), default="grayscale")
    p_enc.add_argument("--states", type=int, default=4)
    p_enc.add_argument("--ecc-pct", type=int, default=15)
    p_enc.add_argument(
        "--compression",
        choices=["auto", *COMPRESSION_NAMES.values()],
        default="auto",
    )
    p_enc.add_argument("--color-family", choices=["print", "maxsep"], default="print")
    p_enc.add_argument("--scale", type=int, default=6, help="Pixels per module.")
    p_enc.add_argument("--quiet-zone", type=int, default=4, help="Quiet zone width in modules.")
    p_enc.add_argument("--json", action="store_true", help="Output JSON summary.")
    p_enc.set_defaults(func=_cmd_encode)

    p_dec = sub.add_parser("decode", help="Decode an XQR symbol image.")
    p_dec.add_argument("image", help="Input image path.")
    p_dec.add_argument("-o", "--output", default=None, help="Write recovered payload to file.")
    p_dec.add_argument("--module-px", type=int, default=10)
    p_dec.add_argument("--shape-module-px", type=int, default=12)
    p_dec.add_argument("--color-space", choices=["lab", "rgb"], default="lab")
    p_dec.add_argument("--erasure-threshold", type=float, default=0.35)
    p_dec.add_argument("--json", action="store_true", help="Output JSON result.")
    p_dec.set_defaults(func=_cmd_decode)

    p_info = sub.add_parser("info", help="Inspect XQR header metadata without full payload decode.")
    p_info.add_argument("image", help="Input image path.")
    p_info.add_argument("--module-px", type=int, default=10)
    p_info.add_argument("--json", action="store_true", help="Output JSON.")
    p_info.set_defaults(func=_cmd_info)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
