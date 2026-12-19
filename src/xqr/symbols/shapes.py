"""Geometric shape states and contour-based feature extraction."""

from __future__ import annotations

import math

import cv2
import numpy as np

SHAPE_NAMES = ("square", "circle", "triangle", "diamond")

# Equal-area target ~0.36 of the cell, leaving room for sampling/print margins.
_SQUARE_SIDE = 0.60
_CIRCLE_RADIUS = 0.34
_TRIANGLE_POINTS = ((0.50, 0.09), (0.06, 0.91), (0.94, 0.91))
_DIAMOND_POINTS = ((0.50, 0.075), (0.925, 0.50), (0.50, 0.925), (0.075, 0.50))


def shape_names(states: int) -> tuple[str, ...]:
    if not (2 <= states <= len(SHAPE_NAMES)):
        raise ValueError(f"shape states must be in 2..{len(SHAPE_NAMES)}")
    return SHAPE_NAMES[:states]


def _polygon_points(points: tuple[tuple[float, float], ...], scale: float, x0: float, y0: float) -> np.ndarray:
    arr = np.array([[x0 + px * scale, y0 + py * scale] for px, py in points], dtype=np.float32)
    return np.round(arr).astype(np.int32)


def draw_shape(
    image: np.ndarray,
    state: int,
    x0: int,
    y0: int,
    size: int,
    *,
    antialias: bool = True,
    color: tuple[int, int, int] = (0, 0, 0),
) -> None:
    """Draw shape `state` into an RGB/BGR/gray image cell at (x0, y0) with side `size`."""
    if state == 0:  # square
        side = _SQUARE_SIDE * size
        margin = (size - side) / 2.0
        p1 = (int(round(x0 + margin)), int(round(y0 + margin)))
        p2 = (int(round(x0 + size - margin)), int(round(y0 + size - margin)))
        cv2.rectangle(image, p1, p2, color, thickness=-1, lineType=cv2.LINE_AA if antialias else cv2.LINE_8)
    elif state == 1:  # circle
        center = (int(round(x0 + size / 2.0)), int(round(y0 + size / 2.0)))
        radius = max(1, int(round(_CIRCLE_RADIUS * size)))
        cv2.circle(image, center, radius, color, thickness=-1, lineType=cv2.LINE_AA if antialias else cv2.LINE_8)
    elif state == 2:  # triangle
        pts = _polygon_points(_TRIANGLE_POINTS, size, x0, y0)
        cv2.fillPoly(image, [pts], color, lineType=cv2.LINE_AA if antialias else cv2.LINE_8)
    elif state == 3:  # diamond
        pts = _polygon_points(_DIAMOND_POINTS, size, x0, y0)
        cv2.fillPoly(image, [pts], color, lineType=cv2.LINE_AA if antialias else cv2.LINE_8)
    else:
        raise ValueError(f"unknown shape state {state}")


def render_shape_patch(state: int, size: int) -> np.ndarray:
    """Render one shape on a white RGB patch (size x size)."""
    patch = np.full((size, size, 3), 255, dtype=np.uint8)
    draw_shape(patch, state, 0, 0, size)
    return patch


def extract_shape_features(patch: np.ndarray, n_radial: int = 8) -> np.ndarray:
    """Extract a fixed-length feature vector from a rectified cell patch.

    Features: area ratio, circularity, extent, solidity, centroid offsets,
    axis-aligned aspect ratio, and a radial profile from the centroid.
    """
    n_features = 7 + n_radial
    if patch is None or patch.size == 0:
        return np.zeros(n_features, dtype=np.float64)
    if patch.ndim == 3:
        gray = cv2.cvtColor(patch, cv2.COLOR_RGB2GRAY).astype(np.float32)
    else:
        gray = patch.astype(np.float32)
    h, w = gray.shape
    if h < 3 or w < 3:
        return np.zeros(n_features, dtype=np.float64)

    p_lo, p_hi = np.percentile(gray, [10, 90])
    contrast = float(p_hi - p_lo)
    if contrast < 12.0:
        return np.zeros(n_features, dtype=np.float64)
    threshold = (p_lo + p_hi) * 0.5
    mask = (gray < threshold).astype(np.uint8) * 255

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return np.zeros(n_features, dtype=np.float64)
    contour = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(contour))
    cell_area = float(h * w)
    if area < 1.0:
        return np.zeros(n_features, dtype=np.float64)

    # Filled contour mask (ignores interior noise).
    filled = np.zeros((h, w), dtype=np.uint8)
    cv2.drawContours(filled, [contour], -1, 255, thickness=-1)

    moments = cv2.moments(filled, binaryImage=True)
    m00 = moments["m00"]
    if m00 <= 0:
        return np.zeros(n_features, dtype=np.float64)
    cx = moments["m10"] / m00
    cy = moments["m01"] / m00

    perimeter = float(cv2.arcLength(contour, True))
    circularity = 4.0 * math.pi * area / (perimeter * perimeter) if perimeter > 0 else 0.0
    x, y, bw, bh = cv2.boundingRect(contour)
    extent = area / float(max(1, bw * bh))
    hull = cv2.convexHull(contour)
    hull_area = float(cv2.contourArea(hull))
    solidity = area / hull_area if hull_area > 0 else 0.0

    # Radial profile: distance from centroid to the last filled sample on each ray.
    max_radius = float(max(h, w))
    steps = max(24, int(max_radius * 2.5))
    profile = []
    for i in range(n_radial):
        theta = 2.0 * math.pi * i / n_radial
        dx = math.cos(theta)
        dy = math.sin(theta)
        last = 0.0
        for step in range(1, steps + 1):
            r = max_radius * step / steps
            px = int(round(cx + dx * r))
            py = int(round(cy + dy * r))
            if px < 0 or px >= w or py < 0 or py >= h:
                break
            if filled[py, px]:
                last = r
        profile.append(last / float(max(h, w)))

    return np.array(
        [
            area / cell_area,
            circularity,
            extent,
            solidity,
            (cx / w) - 0.5,
            (cy / h) - 0.5,
            bw / max(1.0, float(bh)),
            *profile,
        ],
        dtype=np.float64,
    )


def shape_feature_dim(n_radial: int = 8) -> int:
    return 7 + n_radial


def extract_shape_features_batch(patches: np.ndarray, n_radial: int = 8) -> np.ndarray:
    """Vectorized geometric shape features for a batch of cell patches.

    Parameters
    ----------
    patches:
        Array of shape ``(N, H, W, 3)`` or ``(N, H, W)``.

    Returns
    -------
    np.ndarray
        Float64 feature matrix of shape ``(N, 12 + n_radial)`` containing:
        area_ratio, extent, compactness, cx_off, cy_off, aspect,
        top_half_ratio, bottom_half_ratio, corner_ratio, mu20, mu02,
        axis_diag_ratio, and ``n_radial`` normalized ray lengths from centroid.
    """
    arr = np.asarray(patches)
    if arr.ndim == 3:
        gray = arr.astype(np.float32)
    elif arr.ndim == 4:
        gray = (
            0.299 * arr[..., 0].astype(np.float32)
            + 0.587 * arr[..., 1].astype(np.float32)
            + 0.114 * arr[..., 2].astype(np.float32)
        )
    else:
        raise ValueError(f"patches must have 3 or 4 dims, got {arr.shape}")

    n, h, w = gray.shape
    n_features = 12 + n_radial
    out = np.zeros((n, n_features), dtype=np.float64)
    if n == 0 or h < 3 or w < 3:
        return out

    flat = gray.reshape(n, h * w)
    k_lo = max(0, int(0.10 * (h * w - 1)))
    k_hi = min(h * w - 1, int(0.90 * (h * w - 1)))
    part = np.partition(flat, (k_lo, k_hi), axis=1)
    p_lo = part[:, k_lo]
    p_hi = part[:, k_hi]
    contrast = p_hi - p_lo
    valid = contrast >= 12.0
    if not np.any(valid):
        return out

    thr = 0.5 * (p_lo + p_hi)
    mask = (gray < thr[:, None, None]) & valid[:, None, None]
    mask_f = mask.astype(np.float64)
    m00 = mask_f.sum(axis=(1, 2))
    valid &= m00 >= 1.0
    if not np.any(valid):
        return out

    m00_safe = np.where(valid, m00, 1.0)
    ys = np.arange(h, dtype=np.float64)
    xs = np.arange(w, dtype=np.float64)
    cy = (mask_f.sum(axis=2) * ys[None, :]).sum(axis=1) / m00_safe
    cx = (mask_f.sum(axis=1) * xs[None, :]).sum(axis=1) / m00_safe

    # Normalized central second moments (scale-invariant via m00).
    dy2 = (ys[None, :] - cy[:, None]) ** 2
    dx2 = (xs[None, :] - cx[:, None]) ** 2
    mu02 = (mask_f.sum(axis=2) * dy2).sum(axis=1) / (m00_safe * m00_safe)
    mu20 = (mask_f.sum(axis=1) * dx2).sum(axis=1) / (m00_safe * m00_safe)
    # Compactness / normalized moment of inertia (circle is minimum ~ 1/(2*pi) = 0.159).
    compactness = mu20 + mu02

    # Bounding-box extent and aspect ratio.
    row_any = mask.any(axis=2)
    col_any = mask.any(axis=1)
    y_min = np.argmax(row_any, axis=1)
    y_max = (h - 1) - np.argmax(row_any[:, ::-1], axis=1)
    x_min = np.argmax(col_any, axis=1)
    x_max = (w - 1) - np.argmax(col_any[:, ::-1], axis=1)
    bh = np.maximum(1.0, (y_max - y_min + 1).astype(np.float64))
    bw = np.maximum(1.0, (x_max - x_min + 1).astype(np.float64))
    extent = m00_safe / (bw * bh)
    aspect = bw / bh

    # Spatial region occupancies relative to the shape's OWN bounding box / centroid
    # (translation-invariant against sub-pixel rectification shifts).
    top_mass = np.zeros(n, dtype=np.float64)
    bot_mass = np.zeros(n, dtype=np.float64)
    above_cy = mask_f * (ys[None, :, None] < cy[:, None, None])
    below_cy = mask_f * (ys[None, :, None] > cy[:, None, None])
    top_mass = above_cy.sum(axis=(1, 2)) / m00_safe
    bot_mass = below_cy.sum(axis=(1, 2)) / m00_safe

    # Corner occupancy inside the shape's own bounding box (normalized coords [-1, 1]^2).
    ny = (ys[None, :] - y_min[:, None]) / np.maximum(bh[:, None] - 1.0, 1.0)
    nx = (xs[None, :] - x_min[:, None]) / np.maximum(bw[:, None] - 1.0, 1.0)
    in_corner_y = (ny <= 0.25) | (ny >= 0.75)
    in_corner_x = (nx <= 0.25) | (nx >= 0.75)
    corner_mass = (mask_f * in_corner_y[:, :, None] * in_corner_x[:, None, :]).sum(axis=(1, 2)) / m00_safe

    # Vectorized radial profile from centroid.
    max_dim = float(max(h, w))
    steps = max(8, int(round(max_dim * 0.9)))
    radii = np.linspace(max_dim / steps, max_dim * 0.65, steps, dtype=np.float64)
    idx_n = np.arange(n, dtype=np.int32)[:, None]
    radial = np.zeros((n, n_radial), dtype=np.float64)
    # Also compute axis (0, 90, 180, 270 deg) vs diagonal (45, 135, 225, 315 deg) ratio.
    for i in range(n_radial):
        theta = 2.0 * math.pi * i / n_radial
        dx = math.cos(theta)
        dy = math.sin(theta)
        px = np.rint(cx[:, None] + dx * radii[None, :]).astype(np.int32)
        py = np.rint(cy[:, None] + dy * radii[None, :]).astype(np.int32)
        in_bounds = (px >= 0) & (px < w) & (py >= 0) & (py < h)
        px_c = np.clip(px, 0, w - 1)
        py_c = np.clip(py, 0, h - 1)
        hits = in_bounds & mask[idx_n, py_c, px_c]
        # Distance to farthest hit pixel along the ray.
        dist = np.where(hits, radii[None, :], 0.0).max(axis=1)
        radial[:, i] = dist / max_dim

    if n_radial >= 8 and n_radial % 2 == 0:
        axis_mean = radial[:, 0::2].mean(axis=1)
        diag_mean = radial[:, 1::2].mean(axis=1)
        axis_diag_ratio = axis_mean / np.maximum(diag_mean, 1e-4)
    else:
        axis_diag_ratio = np.ones(n, dtype=np.float64)

    out[valid, 0] = m00[valid] / float(h * w)
    out[valid, 1] = extent[valid]
    out[valid, 2] = compactness[valid]
    out[valid, 3] = (cx[valid] / float(w)) - 0.5
    out[valid, 4] = (cy[valid] / float(h)) - 0.5
    out[valid, 5] = aspect[valid]
    out[valid, 6] = top_mass[valid]
    out[valid, 7] = bot_mass[valid]
    out[valid, 8] = corner_mass[valid]
    out[valid, 9] = mu20[valid]
    out[valid, 10] = mu02[valid]
    out[valid, 11] = axis_diag_ratio[valid]
    out[valid, 12:] = radial[valid]
    return out
