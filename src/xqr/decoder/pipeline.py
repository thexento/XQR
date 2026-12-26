"""End-to-end XQR decoder pipeline."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

from xqr.calibration.surface import apply_normalization, fit_surface_model
from xqr.capacity import (
    block_geometry,
    byte_symbol_blocks,
    deinterleave,
    interleave_order,
    total_data_capacity_bytes,
)
from xqr.compression.codecs import decompress
from xqr.constants import (
    KIND_BINARY,
    KIND_COLOR,
    KIND_GRAYSCALE,
    KIND_HYBRID,
    KIND_SHAPE,
)
from xqr.decoder.classify import (
    classify_non_shape_grid,
    classify_shape_features,
    fit_state_classifier,
)
from xqr.decoder.detect import locate_grid
from xqr.decoder.header import read_header_from_rgb
from xqr.decoder.rectify import RectifiedGrid, rectify_and_sample, sample_with_edge_snap
from xqr.encoder.framing import HeaderError, HeaderInfo, crc16_ccitt
from xqr.error_correction.reedsolomon import ReedSolomonError, rs_decode
from xqr.layout import build_layout
from xqr.symbols.mapping import choose_packing, unpack_bytes
from xqr.symbols.shapes import extract_shape_features_batch


@dataclass
class DecodeResult:
    success: bool
    payload: bytes | None = None
    error: str | None = None
    header: HeaderInfo | None = None
    header_source: int | None = None
    header_method: str | None = None
    detection_method: str | None = None
    finder_score: float | None = None
    stats: dict[str, Any] = field(default_factory=dict)
    timing_ms: dict[str, float] = field(default_factory=dict)
    decode_time_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        header_dict = None
        if self.header is not None:
            header_dict = {
                k: (v.hex() if isinstance(v, (bytes, bytearray)) else v)
                for k, v in self.header.__dict__.items()
            }
        return {
            "success": self.success,
            "error": self.error,
            "payload_len": len(self.payload) if self.payload is not None else None,
            "header": header_dict,
            "header_source": self.header_source,
            "header_method": self.header_method,
            "detection_method": self.detection_method,
            "finder_score": self.finder_score,
            "stats": self.stats,
            "timing_ms": self.timing_ms,
            "decode_time_ms": self.decode_time_ms,
        }


def _to_rgb(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
    if image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_RGBA2RGB)
    if image.shape[2] == 3:
        return image
    raise ValueError(f"unsupported image shape {image.shape}")


# Translation-invariant batch feature indices from extract_shape_features_batch:
# area_ratio, extent, compactness, aspect, top_half, bottom_half, corner_ratio,
# mu20, mu02, axis_diag_ratio, and 8 radial rays (drops raw cx_off, cy_off).
_SHAPE_FEATURE_SELECT = np.array(
    [0, 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19],
    dtype=np.int32,
)


def _shape_calibration(
    rg: RectifiedGrid,
    layout,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Return selected shape features (states*samples, D), centroid, scale, spacing."""
    per_state = []
    for state in range(layout.states):
        coords = layout.calibration_coords[state]
        patches = np.stack([rg.cells[r, c] for r, c in coords], axis=0)
        arr = extract_shape_features_batch(patches)[:, _SHAPE_FEATURE_SELECT]
        per_state.append(arr)
    stacked = np.asarray(per_state, dtype=np.float64)  # (states, samples, D)
    centroids_raw = np.median(stacked, axis=1)  # (states, D)
    within_stds = np.median(np.std(stacked, axis=1), axis=0)
    # Floor prevents near-zero-variance features from exploding distances.
    scale = np.maximum(within_stds, 0.02)
    centroids = centroids_raw / scale
    diff = centroids[:, None, :] - centroids[None, :, :]
    dist = np.sqrt(np.sum(diff * diff, axis=2))
    np.fill_diagonal(dist, np.inf)
    spacing = float(np.median(np.min(dist, axis=1)))
    return stacked.reshape(-1, stacked.shape[-1]), centroids, scale, max(spacing, 1e-6)


def _cell_foreground_ratio(patches: np.ndarray) -> np.ndarray:
    """Estimate locally illumination-normalized foreground darkness per cell.

    Computes ``p15 / max(p90, 20)`` on grayscale patches: ~0.0 for black shapes
    on white, ~0.50 for mid-gray shapes on white.
    """
    arr = np.asarray(patches, dtype=np.float32)
    gray = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2] if arr.ndim == 4 else arr
    n, h, w = gray.shape
    flat = gray.reshape(n, h * w)
    k_lo = max(0, int(0.15 * (h * w - 1)))
    k_hi = min(h * w - 1, int(0.90 * (h * w - 1)))
    part = np.partition(flat, (k_lo, k_hi), axis=1)
    p_lo = part[:, k_lo]
    p_hi = np.maximum(part[:, k_hi], 20.0)
    return (p_lo / p_hi).astype(np.float64)


def _hybrid_calibration(
    rg: RectifiedGrid,
    layout,
) -> tuple[np.ndarray, np.ndarray, float, float, float, float]:
    """Fit decoupled shape centroids + foreground tone threshold for hybrid mode.

    Pools both foreground tones for each shape (2*8 = 16 samples/shape) and all
    shapes for each tone (n_shapes*8 samples/tone).
    """
    n_shapes = layout.states // 2
    shape_groups: list[list[np.ndarray]] = [[] for _ in range(n_shapes)]
    tone_groups: list[list[np.ndarray]] = [[], []]
    for state in range(layout.states):
        coords = layout.calibration_coords[state]
        patches = np.stack([rg.cells[r, c] for r, c in coords], axis=0)
        feats = extract_shape_features_batch(patches)[:, _SHAPE_FEATURE_SELECT]
        tones = _cell_foreground_ratio(patches)
        shape_groups[state // 2].append(feats)
        tone_groups[state % 2].append(tones)

    shape_stacked = np.asarray([np.concatenate(g, axis=0) for g in shape_groups], dtype=np.float64)
    centroids_raw = np.median(shape_stacked, axis=1)
    within_stds = np.median(np.std(shape_stacked, axis=1), axis=0)
    scale = np.maximum(within_stds, 0.02)
    centroids = centroids_raw / scale
    diff = centroids[:, None, :] - centroids[None, :, :]
    dist = np.sqrt(np.sum(diff * diff, axis=2))
    np.fill_diagonal(dist, np.inf)
    shape_spacing = float(np.median(np.min(dist, axis=1)))

    tone0 = float(np.median(np.concatenate(tone_groups[0])))
    tone1 = float(np.median(np.concatenate(tone_groups[1])))
    tone_mid = 0.5 * (tone0 + tone1)
    tone_spacing = max(abs(tone1 - tone0), 1e-6)
    return centroids, scale, max(shape_spacing, 1e-6), tone0, tone1, tone_mid


def _decode_rs_blocks(
    stream: bytes,
    stream_conf: np.ndarray,
    geometry,
    erasure_threshold: float,
    *,
    allow_erasures: bool = True,
) -> tuple[bytes, dict[str, Any]]:
    """Deinterleave and RS-decode all blocks using safe ascending erasure attempts.

    Trying 0 erasures first preserves the full error-detection/correction radius
    and prevents silent RS miscorrection caused by over-erasing. Automatic
    erasure limits are capped at ``max(0, p_size - 2)`` so at least two parity
    symbols always remain for syndrome checking.
    """
    data_blocks, parity_blocks = deinterleave(stream, geometry)
    order = interleave_order(geometry)
    block_conf: list[np.ndarray] = []
    for d_size, p_size in zip(geometry.data_sizes, geometry.parity_sizes):
        block_conf.append(np.ones(d_size + p_size, dtype=np.float32))
    for stream_pos, (block_index, is_parity, pos) in enumerate(order):
        d_size = geometry.data_sizes[block_index]
        codeword_pos = pos if not is_parity else d_size + pos
        if codeword_pos < len(block_conf[block_index]):
            block_conf[block_index][codeword_pos] = stream_conf[stream_pos]

    corrected_data: list[bytes] = []
    total_corrected = 0
    total_erasures = 0
    erasure_blocks = 0
    failed_blocks = 0
    attempts_total = 0
    block_details: list[dict[str, int]] = []

    for block_index in range(geometry.n_blocks):
        d_size = geometry.data_sizes[block_index]
        p_size = geometry.parity_sizes[block_index]
        codeword = bytes(data_blocks[block_index]) + bytes(parity_blocks[block_index])
        conf = block_conf[block_index]

        # Never erase all parity symbols: leave >= 2 parity bytes for checking.
        max_safe_erasures = max(0, p_size - 2)
        if allow_erasures and erasure_threshold > 0.0 and max_safe_erasures > 0:
            order_idx = np.argsort(conf)
            low = [int(pos) for pos in order_idx if conf[pos] < erasure_threshold]
            low = low[:max_safe_erasures]
            n_low = len(low)
            limits = sorted(
                {
                    0,
                    min(max_safe_erasures, n_low // 4),
                    min(max_safe_erasures, n_low // 2),
                    min(max_safe_erasures, (3 * n_low) // 4),
                    min(max_safe_erasures, n_low),
                }
            )
        else:
            low = []
            limits = [0]

        success = False
        block_attempts = 0
        used_erasures = 0
        corrected_count = 0
        for limit in limits:
            block_attempts += 1
            try:
                result = rs_decode(codeword, p_size, erasures=low[:limit])
                corrected_data.append(result.data[:d_size])
                total_corrected += result.corrected
                total_erasures += result.erasures_used
                corrected_count = result.corrected
                used_erasures = result.erasures_used
                success = True
                break
            except ReedSolomonError:
                continue
        attempts_total += block_attempts
        if not success:
            failed_blocks += 1
            corrected_data.append(bytes(data_blocks[block_index]))
            block_details.append(
                {
                    "block": block_index,
                    "data": d_size,
                    "parity": p_size,
                    "failed": 1,
                    "attempts": block_attempts,
                }
            )
            continue
        if used_erasures:
            erasure_blocks += 1
        block_details.append(
            {
                "block": block_index,
                "data": d_size,
                "parity": p_size,
                "failed": 0,
                "attempts": block_attempts,
                "corrected": int(corrected_count),
                "erasures": int(used_erasures),
            }
        )

    stats = {
        "blocks": geometry.n_blocks,
        "failed_blocks": failed_blocks,
        "erasure_blocks": erasure_blocks,
        "total_corrected_bytes": total_corrected,
        "total_erasures": total_erasures,
        "rs_attempts": attempts_total,
        "block_details": block_details,
    }
    return b"".join(corrected_data), stats


def decode_image(
    image: np.ndarray | str,
    *,
    truth: Any | None = None,
    module_px: int = 10,
    shape_module_px: int = 12,
    color_space: str = "lab",
    erasure_threshold: float = 0.35,
) -> DecodeResult:
    """Decode an XQR symbol image.

    `truth`, when supplied, is an EncodedSymbol used only to compute symbol-error
    diagnostics; it never influences decoding.
    """
    start = time.perf_counter()
    timing: dict[str, float] = {}
    if isinstance(image, str):
        bgr = cv2.imread(image, cv2.IMREAD_COLOR)
        if bgr is None:
            return DecodeResult(success=False, error=f"could not read image: {image}")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    else:
        rgb = _to_rgb(image)

    # 1. Locate grid and rectify.
    t = time.perf_counter()
    try:
        corners, detection = locate_grid(rgb)
    except Exception as exc:
        return DecodeResult(success=False, error=f"grid detection failed: {exc}")
    detection_method = corners.method
    finder_score = detection.score if detection is not None else None
    timing["detect_ms"] = (time.perf_counter() - t) * 1000.0

    t = time.perf_counter()
    rg = rectify_and_sample(rgb, corners.corners, module_px=module_px)
    timing["rectify_ms"] = (time.perf_counter() - t) * 1000.0

    # 2. Header decode (layout header coordinates are state-independent).
    t = time.perf_counter()
    header_layout = build_layout(2, "grayscale")
    try:
        hd = read_header_from_rgb(rg.module_rgb, header_layout)
    except HeaderError as exc:
        return DecodeResult(
            success=False,
            error=f"header decode failed: {exc}",
            detection_method=detection_method,
            finder_score=finder_score,
            timing_ms=timing,
            decode_time_ms=(time.perf_counter() - start) * 1000.0,
        )
    timing["header_ms"] = (time.perf_counter() - t) * 1000.0
    header = hd.info

    try:
        layout = build_layout(header.states, header.kind)
    except Exception as exc:
        return DecodeResult(
            success=False,
            error=f"invalid header layout: {exc}",
            header=header,
            header_source=hd.source,
            header_method=hd.method,
            detection_method=detection_method,
            finder_score=finder_score,
            timing_ms=timing,
            decode_time_ms=(time.perf_counter() - start) * 1000.0,
        )

    # 3. Shape and hybrid images get a second, higher-resolution rectification.
    if header.kind in (KIND_SHAPE, KIND_HYBRID):
        t = time.perf_counter()
        rg = rectify_and_sample(rgb, corners.corners, module_px=shape_module_px)
        timing["rectify_shape_ms"] = (time.perf_counter() - t) * 1000.0
        # Re-read the header at the new resolution (same header expected).
        try:
            hd = read_header_from_rgb(rg.module_rgb, layout)
            header = hd.info
        except HeaderError:
            pass

    # 4. Calibration and classification.
    t = time.perf_counter()
    stats: dict[str, Any] = {}
    try:
        if header.kind == KIND_SHAPE:
            if header.states > 4:
                raise ValueError("shape decoding supports 2..4 states")
            cal_feats, shape_centroids, shape_scale, shape_spacing = _shape_calibration(rg, layout)
            data_coords = layout.data_coords
            rr = np.array([r for r, _ in data_coords], dtype=np.int32)
            cc = np.array([c for _, c in data_coords], dtype=np.int32)
            data_patches = rg.cells[rr, cc]
            feats = extract_shape_features_batch(data_patches)[:, _SHAPE_FEATURE_SELECT]
            scaled = feats / shape_scale
            states_arr, margins, confs = classify_shape_features(
                shape_centroids, shape_spacing, lambda x: x, scaled
            )
            data_states = states_arr
            data_margin = margins
            data_conf = confs
            stats["shape_calibration_min_state_spacing"] = shape_spacing
            stats["shape_within_scale"] = shape_scale.tolist()
            stats["mean_confidence"] = float(np.mean(data_conf))
            stats["low_confidence_fraction"] = float(np.mean(data_conf < erasure_threshold))
            timing["classify_ms"] = (time.perf_counter() - t) * 1000.0
        elif header.kind == KIND_HYBRID:
            if header.states not in (4, 6, 8):
                raise ValueError("hybrid decoding supports 4, 6, or 8 states")
            shape_centroids, shape_scale, shape_spacing, tone0, tone1, tone_mid = _hybrid_calibration(
                rg, layout
            )
            data_coords = layout.data_coords
            rr = np.array([r for r, _ in data_coords], dtype=np.int32)
            cc = np.array([c for _, c in data_coords], dtype=np.int32)
            data_patches = rg.cells[rr, cc]
            feats = extract_shape_features_batch(data_patches)[:, _SHAPE_FEATURE_SELECT]
            scaled = feats / shape_scale
            shape_idx, shape_margins, shape_confs = classify_shape_features(
                shape_centroids, shape_spacing, lambda x: x, scaled
            )
            tones = _cell_foreground_ratio(data_patches)
            tone_idx = (tones >= tone_mid).astype(np.int16) if tone1 >= tone0 else (tones < tone_mid).astype(np.int16)
            tone_spacing = max(abs(tone1 - tone0), 1e-6)
            tone_confs = (np.abs(tones - tone_mid) / (0.5 * tone_spacing)).astype(np.float32)
            data_states = (shape_idx * 2 + tone_idx).astype(np.int16)
            data_margin = shape_margins
            data_conf = np.minimum(shape_confs, tone_confs)
            stats["shape_calibration_min_state_spacing"] = shape_spacing
            stats["hybrid_tone_centroids"] = [tone0, tone1]
            stats["hybrid_tone_threshold"] = tone_mid
            stats["mean_confidence"] = float(np.mean(data_conf))
            stats["low_confidence_fraction"] = float(np.mean(data_conf < erasure_threshold))
            timing["classify_ms"] = (time.perf_counter() - t) * 1000.0
        else:
            # Blind Sobel edge-energy local lattice snapping + 9-point anchor phase lock
            # removes arbitrary lens barrel/pincushion distortion, screen bowing, and
            # LCD/Bayer neighbour bleed (falls back cleanly to polywarp when flat).
            poly_rgb, poly_markers = sample_with_edge_snap(
                rg.canvas, rg.margin_px, rg.module_px, rg.grid_size, sample_radius_px=1
            )
            stats["edge_snap_markers"] = poly_markers
            surface = fit_surface_model(
                poly_rgb,
                layout,
                hd.header_bits,
                rg.quiet_zone_rgb,
                rg.quiet_zone_coords,
            )
            norm = apply_normalization(poly_rgb, layout, surface)
            classifier = fit_state_classifier(norm.normalized, layout, header.kind, color_space=color_space)
            state_grid, margin_grid, conf_grid, features_grid = classify_non_shape_grid(
                norm.normalized, classifier
            )
            data_coords = layout.data_coords
            rr = np.array([r for r, _ in data_coords], dtype=np.int32)
            cc = np.array([c for _, c in data_coords], dtype=np.int32)

            # Unsupervised core-margin centroid refinement (colour only): fixes
            # drift between the 8-sample upper-left calibration strip and the
            # 30k data modules without ever touching ground truth.
            if header.kind == KIND_COLOR and header.states >= 3:
                data_feats = features_grid[rr, cc].astype(np.float64)
                cents = classifier.centroids.copy()
                margin_floor = 8.0 if color_space == "lab" else 0.08
                for _ in range(3):
                    diff = data_feats[:, None, :] - cents[None, :, :]
                    dist = np.sqrt(np.sum(diff * diff, axis=2))
                    order = np.argsort(dist, axis=1)
                    d1 = dist[np.arange(len(data_feats)), order[:, 0]]
                    d2 = dist[np.arange(len(data_feats)), order[:, 1]]
                    lbl = order[:, 0]
                    good = (d2 - d1) > margin_floor
                    updated = False
                    for s in range(header.states):
                        m = good & (lbl == s)
                        if int(m.sum()) >= 100:
                            cents[s] = np.median(data_feats[m], axis=0)
                            updated = True
                    if not updated:
                        break
                classifier.centroids = cents
                diff = cents[:, None, :] - cents[None, :, :]
                cdist = np.sqrt(np.sum(diff * diff, axis=2))
                np.fill_diagonal(cdist, np.inf)
                classifier.state_spacing = max(float(np.median(np.min(cdist, axis=1))), 1e-9)
                data_states, data_margin, data_conf = classifier.classify(data_feats)
                stats["centroid_em_refined"] = True
            else:
                data_states = state_grid[rr, cc]
                data_margin = margin_grid[rr, cc]
                data_conf = conf_grid[rr, cc]
            stats["surface"] = {
                "n_white": surface.n_white,
                "n_black": surface.n_black,
                "white_inliers": surface.white_inliers,
                "black_inliers": surface.black_inliers,
                "white_rms": surface.white_rms,
                "black_rms": surface.black_rms,
            }
            stats["state_spacing"] = classifier.state_spacing
            stats["centroids"] = classifier.centroids.tolist()
            stats["mean_confidence"] = float(np.mean(data_conf))
            stats["low_confidence_fraction"] = float(np.mean(data_conf < erasure_threshold))
            timing["classify_ms"] = (time.perf_counter() - t) * 1000.0
    except Exception as exc:
        return DecodeResult(
            success=False,
            error=f"classification failed: {exc}",
            header=header,
            header_source=hd.source,
            header_method=hd.method,
            detection_method=detection_method,
            finder_score=finder_score,
            stats=stats,
            timing_ms=timing,
            decode_time_ms=(time.perf_counter() - start) * 1000.0,
        )

    # Optional ground-truth diagnostics (never used for decoding).
    if truth is not None:
        truth_states = np.array([truth.module_states[r, c] for r, c in layout.data_coords], dtype=np.int16)
        symbol_errors = int(np.sum(truth_states != data_states))
        stats["symbol_errors"] = symbol_errors
        stats["symbol_error_rate"] = symbol_errors / max(1, len(data_states))
        stats["data_symbols"] = len(data_states)

    # 5. Unpack, deinterleave and Reed-Solomon decode.
    t = time.perf_counter()
    try:
        total_bytes = total_data_capacity_bytes(layout)
        packing = choose_packing(layout.states, layout.n_data)
        symbols = [int(x) for x in data_states.tolist()]
        symbols.extend([0] * (layout.n_data - len(symbols)))
        stream, block_values = unpack_bytes(symbols, total_bytes, packing)
        block_conf = []
        n_blocks_used = (total_bytes * 8 + packing.bits_per_block - 1) // packing.bits_per_block
        for j in range(n_blocks_used):
            lo = j * packing.k
            conf_slice = data_conf[lo : min(lo + packing.k, len(data_conf))]
            c = float(np.min(conf_slice)) if len(conf_slice) else 0.0
            if j < len(block_values) and block_values[j] >= (1 << packing.bits_per_block):
                c = 0.0
            block_conf.append(c)
        byte_blocks = byte_symbol_blocks(total_bytes, packing)
        stream_conf = np.empty(total_bytes, dtype=np.float32)
        for byte_index, blocks in enumerate(byte_blocks):
            stream_conf[byte_index] = min(block_conf[b] for b in blocks) if blocks else 1.0
        geometry = block_geometry(total_bytes, header.ecc_pct)
        stats["packing_k"] = packing.k
        stats["packing_bits_per_block"] = packing.bits_per_block
        stats["total_bytes"] = total_bytes
        stats["data_bytes"] = geometry.data_bytes
        stats["parity_bytes"] = geometry.parity_bytes
        stats["n_blocks"] = geometry.n_blocks
        # For shapes/hybrid, nearest-centroid margins in scaled feature space are not
        # calibrated as erasure probabilities unless explicitly requested.
        effective_erasure = 0.0 if header.kind in (KIND_SHAPE, KIND_HYBRID) else erasure_threshold
        decoded_data, rs_stats = _decode_rs_blocks(
            stream, stream_conf, geometry, effective_erasure, allow_erasures=effective_erasure > 0.0
        )
        stats["rs"] = rs_stats
        timing["ecc_ms"] = (time.perf_counter() - t) * 1000.0
    except Exception as exc:
        return DecodeResult(
            success=False,
            error=f"unpack/ecc failed: {exc}",
            header=header,
            header_source=hd.source,
            header_method=hd.method,
            detection_method=detection_method,
            finder_score=finder_score,
            stats=stats,
            timing_ms=timing,
            decode_time_ms=(time.perf_counter() - start) * 1000.0,
        )

    def _try_extract(candidate_data: bytes) -> tuple[bytes | None, str | None]:
        if header.compressed_len > len(candidate_data):
            return None, "compressed length exceeds decoded data"
        try:
            out = decompress(
                candidate_data[: header.compressed_len],
                header.compression,
                expected_len=header.original_len,
            )
        except Exception as exc:
            return None, f"decompression failed: {exc}"
        crc_val = crc16_ccitt(out)
        if crc_val != header.payload_crc16:
            return None, f"CRC mismatch: {crc_val:04x} != {header.payload_crc16:04x}"
        return out, None

    if rs_stats["failed_blocks"]:
        return DecodeResult(
            success=False,
            error=f"{rs_stats['failed_blocks']} RS block(s) could not be corrected",
            header=header,
            header_source=hd.source,
            header_method=hd.method,
            detection_method=detection_method,
            finder_score=finder_score,
            stats=stats,
            timing_ms=timing,
            decode_time_ms=(time.perf_counter() - start) * 1000.0,
        )

    # 6. Decompress and verify integrity; retry pure-error RS if erasures miscorrected.
    t = time.perf_counter()
    payload, extract_error = _try_extract(decoded_data)
    if payload is None and rs_stats["total_erasures"] > 0:
        retry_data, retry_stats = _decode_rs_blocks(
            stream, stream_conf, geometry, 0.0, allow_erasures=False
        )
        if retry_stats["failed_blocks"] == 0:
            retry_payload, retry_error = _try_extract(retry_data)
            if retry_payload is not None:
                payload = retry_payload
                extract_error = None
                rs_stats = retry_stats
                stats["rs"] = rs_stats
                stats["rs_retried_without_erasures"] = True
            else:
                extract_error = retry_error
    if payload is None:
        timing["decompress_ms"] = (time.perf_counter() - t) * 1000.0
        return DecodeResult(
            success=False,
            error=extract_error or "payload extraction failed",
            header=header,
            header_source=hd.source,
            header_method=hd.method,
            detection_method=detection_method,
            finder_score=finder_score,
            stats=stats,
            timing_ms=timing,
            decode_time_ms=(time.perf_counter() - start) * 1000.0,
        )
    timing["decompress_ms"] = (time.perf_counter() - t) * 1000.0
    total_ms = (time.perf_counter() - start) * 1000.0
    return DecodeResult(
        success=True,
        payload=payload,
        header=header,
        header_source=hd.source,
        header_method=hd.method,
        detection_method=detection_method,
        finder_score=finder_score,
        stats=stats,
        timing_ms=timing,
        decode_time_ms=total_ms,
    )
