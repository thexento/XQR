"""Perspective rectification and module-grid sampling."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from xqr.constants import ALIGNMENT_CENTERS, GRID_SIZE


@dataclass
class RectifiedGrid:
    canvas: np.ndarray  # RGB, includes quiet-zone margin
    margin_px: int
    module_px: int
    grid_size: int
    cells: np.ndarray  # (grid, grid, S, S, 3) uint8
    module_rgb: np.ndarray  # (grid, grid, 3) float32 central mean RGB
    quiet_zone_rgb: np.ndarray  # (K, 3) float32 samples, pure white reference
    quiet_zone_coords: np.ndarray  # (K, 2) float32 (row, col) module coordinates


def rectify_image(
    image_rgb: np.ndarray,
    corners: np.ndarray,
    *,
    module_px: int = 10,
    margin_modules: int = 4,
    grid_size: int = GRID_SIZE,
) -> tuple[np.ndarray, int]:
    """Warp the outer grid corners to an axis-aligned canonical canvas."""
    if image_rgb.ndim == 2:
        image_rgb = cv2.cvtColor(image_rgb, cv2.COLOR_GRAY2RGB)
    elif image_rgb.shape[2] == 4:
        image_rgb = cv2.cvtColor(image_rgb, cv2.COLOR_RGBA2RGB)
    margin_px = int(margin_modules * module_px)
    body = int(grid_size * module_px)
    total = body + 2 * margin_px
    dst = np.array(
        [
            [margin_px, margin_px],
            [margin_px + body, margin_px],
            [margin_px + body, margin_px + body],
            [margin_px, margin_px + body],
        ],
        dtype=np.float32,
    )
    src = np.asarray(corners, dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(src, dst)
    canvas = cv2.warpPerspective(
        image_rgb,
        matrix,
        (total, total),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return canvas, margin_px


def sample_rectified(
    canvas: np.ndarray,
    margin_px: int,
    module_px: int,
    grid_size: int = GRID_SIZE,
) -> RectifiedGrid:
    body = grid_size * module_px
    grid = canvas[margin_px : margin_px + body, margin_px : margin_px + body]
    cells = grid.reshape(grid_size, module_px, grid_size, module_px, 3).transpose(0, 2, 1, 3, 4)
    a = int(round(module_px * 0.25))
    b = int(round(module_px * 0.75))
    if b <= a:
        a, b = 0, module_px
    module_rgb = cells[:, :, a:b, a:b, :].mean(axis=(2, 3)).astype(np.float32)

    # Quiet-zone samples: a sparse ring of cells outside the grid.
    samples: list[np.ndarray] = []
    sample_coords: list[tuple[float, float]] = []
    offsets = (-1, -2, -3)
    step = max(4, grid_size // 24)
    for idx in range(0, grid_size, step):
        for off in offsets:
            for r, c in ((off, idx), (grid_size - 1 - off, idx), (idx, off), (idx, grid_size - 1 - off)):
                cx = margin_px + int(round((c + 0.5) * module_px))
                cy = margin_px + int(round((r + 0.5) * module_px))
                half = max(1, module_px // 4)
                x0, x1 = max(0, cx - half), min(canvas.shape[1], cx + half)
                y0, y1 = max(0, cy - half), min(canvas.shape[0], cy + half)
                if x1 > x0 and y1 > y0:
                    samples.append(canvas[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0))
                    sample_coords.append((float(r), float(c)))
    quiet_rgb = np.asarray(samples, dtype=np.float32) if samples else np.empty((0, 3), dtype=np.float32)
    quiet_coords = (
        np.asarray(sample_coords, dtype=np.float32) if sample_coords else np.empty((0, 2), dtype=np.float32)
    )
    return RectifiedGrid(
        canvas=canvas,
        margin_px=margin_px,
        module_px=module_px,
        grid_size=grid_size,
        cells=cells,
        module_rgb=module_rgb,
        quiet_zone_rgb=quiet_rgb,
        quiet_zone_coords=quiet_coords,
    )


def _alignment_template_rect(module_px: int) -> np.ndarray:
    pat = np.array(
        [
            [0, 0, 0, 0, 0],
            [0, 255, 255, 255, 0],
            [0, 255, 0, 255, 0],
            [0, 255, 255, 255, 0],
            [0, 0, 0, 0, 0],
        ],
        dtype=np.float32,
    )
    return cv2.resize(pat, (5 * module_px, 5 * module_px), interpolation=cv2.INTER_NEAREST)


def sample_with_polywarp(
    canvas: np.ndarray,
    margin_px: int,
    module_px: int,
    grid_size: int = GRID_SIZE,
    *,
    sample_radius_px: int = 1,
) -> tuple[np.ndarray, int]:
    """Sample module centres after correcting smooth lens/screen barrel distortion.

    Fits a 6-parameter quadratic displacement field ``(dx, dy)`` from the 3 finder
    centres (assumed anchored at 0) plus up to 6 template-matched alignment
    patterns inside the rectified canvas, then averages a tight
    ``(2*r+1) x (2*r+1)`` bilinear window around each shifted module centre.
    Returns ``(module_rgb, n_markers_used)``.
    """
    if canvas.ndim == 3:
        gray = cv2.cvtColor(canvas, cv2.COLOR_RGB2GRAY)
    else:
        gray = canvas
    h, w = gray.shape
    tmpl = _alignment_template_rect(module_px)
    th, tw = tmpl.shape
    pts_rc: list[tuple[float, float]] = [
        (3.5, 3.5),
        (3.5, grid_size - 3.5),
        (grid_size - 3.5, 3.5),
    ]
    dxs: list[float] = [0.0, 0.0, 0.0]
    dys: list[float] = [0.0, 0.0, 0.0]
    half = max(th // 2 + 12, int(round(4.0 * module_px)))

    for rc, cc_a in ALIGNMENT_CENTERS:
        cx = margin_px + (cc_a + 0.5) * module_px
        cy = margin_px + (rc + 0.5) * module_px
        x0 = max(0, int(round(cx - half)))
        y0 = max(0, int(round(cy - half)))
        x1 = min(w, int(round(cx + half)))
        y1 = min(h, int(round(cy + half)))
        if (x1 - x0) <= tw or (y1 - y0) <= th:
            continue
        roi = gray[y0:y1, x0:x1].astype(np.float32)
        res = cv2.matchTemplate(roi, tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= 0.55:
            px = x0 + max_loc[0] + tw * 0.5
            py = y0 + max_loc[1] + th * 0.5
            pts_rc.append((float(rc + 0.5), float(cc_a + 0.5)))
            dxs.append(px - cx)
            dys.append(py - cy)

    # Need at least 6 points (3 finders + >= 3 alignment patterns) for a well-conditioned quadratic.
    if len(pts_rc) < 6:
        a = max(0, int(round(module_px * 0.35)))
        b = min(module_px, int(round(module_px * 0.65)))
        if b <= a:
            a, b = 0, module_px
        body = grid_size * module_px
        grid = canvas[margin_px : margin_px + body, margin_px : margin_px + body]
        cells = grid.reshape(grid_size, module_px, grid_size, module_px, 3).transpose(0, 2, 1, 3, 4)
        return cells[:, :, a:b, a:b, :].mean(axis=(2, 3)).astype(np.float32), len(pts_rc)

    rr_p = np.array([p[0] for p in pts_rc], dtype=np.float64)
    cc_p = np.array([p[1] for p in pts_rc], dtype=np.float64)
    x = 2.0 * cc_p / (grid_size - 1) - 1.0
    y = 2.0 * rr_p / (grid_size - 1) - 1.0
    design = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=-1)
    dx_arr = np.asarray(dxs, dtype=np.float64)
    dy_arr = np.asarray(dys, dtype=np.float64)
    # Guard against wild outlier matches (cap plausible residual shift at 1.5 modules).
    if float(np.max(np.hypot(dx_arr, dy_arr))) > 1.5 * module_px:
        a = max(0, int(round(module_px * 0.35)))
        b = min(module_px, int(round(module_px * 0.65)))
        if b <= a:
            a, b = 0, module_px
        body = grid_size * module_px
        grid = canvas[margin_px : margin_px + body, margin_px : margin_px + body]
        cells = grid.reshape(grid_size, module_px, grid_size, module_px, 3).transpose(0, 2, 1, 3, 4)
        return cells[:, :, a:b, a:b, :].mean(axis=(2, 3)).astype(np.float32), len(pts_rc)

    cx_coef = np.linalg.lstsq(design, dx_arr, rcond=None)[0]
    cy_coef = np.linalg.lstsq(design, dy_arr, rcond=None)[0]
    gr, gc = np.meshgrid(
        np.arange(grid_size, dtype=np.float64),
        np.arange(grid_size, dtype=np.float64),
        indexing="ij",
    )
    gx = 2.0 * gc / (grid_size - 1) - 1.0
    gy = 2.0 * gr / (grid_size - 1) - 1.0
    g_design = np.stack([np.ones_like(gx), gx, gy, gx * gx, gx * gy, gy * gy], axis=-1)
    cx_map = margin_px + (gc + 0.5) * module_px + (g_design @ cx_coef)
    cy_map = margin_px + (gr + 0.5) * module_px + (g_design @ cy_coef)

    r_px = max(0, int(sample_radius_px))
    offsets = range(-r_px, r_px + 1)
    acc = np.zeros((grid_size, grid_size, 3), dtype=np.float32)
    count = 0
    for oy in offsets:
        my = (cy_map + oy).astype(np.float32)
        for ox in offsets:
            mx = (cx_map + ox).astype(np.float32)
            acc += cv2.remap(
                canvas, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
            ).astype(np.float32)
            count += 1
    return acc / float(count), len(pts_rc)


def sample_with_edge_snap(
    canvas: np.ndarray,
    margin_px: int,
    module_px: int,
    grid_size: int = GRID_SIZE,
    *,
    n_tiles: int = 11,
    sample_radius_px: int = 1,
) -> tuple[np.ndarray, int]:
    """Sample module centres via blind local Sobel edge-energy minimisation.

    Every module border creates a luminance gradient peak ``|dI/dx|``, ``|dI/dy|``
    while module centres sit at gradient minima. Evaluating candidate sub-module
    shifts inside an ``n_tiles x n_tiles`` lattice, unwrapping circularly in 2-D,
    and anchoring to the known 3 finder + 6 alignment markers removes arbitrary
    lens barrel/pincushion distortion, screen bowing, and perspective residual —
    all 100% blind (zero ground truth).

    Falls back to ``sample_with_polywarp`` when ``module_px < 6`` or when edge
    contrast is too low (e.g., sparse all-white patches).
    """
    if module_px < 6:
        return sample_with_polywarp(
            canvas, margin_px, module_px, grid_size, sample_radius_px=sample_radius_px
        )

    gray = cv2.cvtColor(canvas, cv2.COLOR_RGB2GRAY).astype(np.float32) if canvas.ndim == 3 else canvas.astype(np.float32)
    h, w = gray.shape
    ex = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
    ey = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
    tile_edges = np.linspace(0, grid_size, n_tiles + 1).astype(int)
    cand = np.arange(-module_px // 2, module_px // 2 + 1, dtype=np.float32)
    n_cand = len(cand)

    # First locate alignment markers to anchor integer-module phase unambiguously.
    tmpl = _alignment_template_rect(module_px)
    th, tw = tmpl.shape
    half = max(th // 2 + 12, int(round(4.0 * module_px)))
    anchor_r: list[float] = [3.5, 3.5, grid_size - 3.5]
    anchor_c: list[float] = [3.5, grid_size - 3.5, 3.5]
    anchor_dx: list[float] = [0.0, 0.0, 0.0]
    anchor_dy: list[float] = [0.0, 0.0, 0.0]
    for rc, cc_a in ALIGNMENT_CENTERS:
        cx = margin_px + (cc_a + 0.5) * module_px
        cy = margin_px + (rc + 0.5) * module_px
        x0 = max(0, int(round(cx - half)))
        y0 = max(0, int(round(cy - half)))
        x1 = min(w, int(round(cx + half)))
        y1 = min(h, int(round(cy + half)))
        if (x1 - x0) <= tw or (y1 - y0) <= th:
            continue
        roi = gray[y0:y1, x0:x1]
        res = cv2.matchTemplate(roi, tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= 0.50:
            anchor_r.append(float(rc + 0.5))
            anchor_c.append(float(cc_a + 0.5))
            anchor_dx.append((x0 + max_loc[0] + tw * 0.5) - cx)
            anchor_dy.append((y0 + max_loc[1] + th * 0.5) - cy)

    # Evaluate separable periodic shift per tile with sub-pixel parabolic refinement.
    best_dx = np.zeros((n_tiles, n_tiles), dtype=np.float64)
    best_dy = np.zeros((n_tiles, n_tiles), dtype=np.float64)
    conf_x = np.zeros((n_tiles, n_tiles), dtype=np.float64)
    conf_y = np.zeros((n_tiles, n_tiles), dtype=np.float64)

    def _refine_periodic(energies: np.ndarray) -> tuple[float, float]:
        idx = int(np.argmin(energies))
        e_lo = float(energies[idx])
        e_hi = float(energies.max())
        conf = (e_hi - e_lo) / max(e_hi, 1e-6)
        # Parabolic sub-pixel interpolation across periodic wrap.
        em = float(energies[(idx - 1) % n_cand])
        ep = float(energies[(idx + 1) % n_cand])
        denom = em - 2.0 * e_lo + ep
        frac = 0.0
        if abs(denom) > 1e-6:
            frac = float(np.clip(0.5 * (em - ep) / denom, -0.5, 0.5))
        return float(cand[idx]) + frac, conf

    for ti in range(n_tiles):
        r0, r1 = tile_edges[ti], tile_edges[ti + 1]
        rr_t = np.arange(r0, r1, dtype=np.float32)
        yc_base = margin_px + (rr_t + 0.5) * module_px
        yc_int = np.clip(np.rint(yc_base).astype(np.int32), 0, h - 1)
        for tj in range(n_tiles):
            c0, c1 = tile_edges[tj], tile_edges[tj + 1]
            cc_t = np.arange(c0, c1, dtype=np.float32)
            xc_base = margin_px + (cc_t + 0.5) * module_px
            xc_int = np.clip(np.rint(xc_base).astype(np.int32), 0, w - 1)

            en_x = np.empty(n_cand, dtype=np.float64)
            en_y = np.empty(n_cand, dtype=np.float64)
            for k, d in enumerate(cand):
                xs = np.clip(np.rint(xc_base + d).astype(np.int32), 0, w - 1)
                ys = np.clip(np.rint(yc_base + d).astype(np.int32), 0, h - 1)
                en_x[k] = float(ex[np.ix_(yc_int, xs)].mean())
                en_y[k] = float(ey[np.ix_(ys, xc_int)].mean())
            best_dx[ti, tj], conf_x[ti, tj] = _refine_periodic(en_x)
            best_dy[ti, tj], conf_y[ti, tj] = _refine_periodic(en_y)

    # Smooth circular confidence check; fall back cleanly on flat synthetic images.
    if float(np.median(conf_x)) < 0.08 or float(np.median(conf_y)) < 0.08:
        return sample_with_polywarp(
            canvas, margin_px, module_px, grid_size, sample_radius_px=sample_radius_px
        )

    # Anchor periodic tile shifts directly to the 9-point quadratic alignment prior
    # so EVERY tile picks the exact nearest integer-module phase (zero wrap slip).
    if len(anchor_r) >= 6:
        ar_f = np.asarray(anchor_r, dtype=np.float64)
        ac_f = np.asarray(anchor_c, dtype=np.float64)
        ax = 2.0 * ac_f / (grid_size - 1) - 1.0
        ay = 2.0 * ar_f / (grid_size - 1) - 1.0
        A = np.stack([np.ones_like(ax), ax, ay, ax * ax, ax * ay, ay * ay], axis=-1)
        cx_coef = np.linalg.lstsq(A, np.asarray(anchor_dx, dtype=np.float64), rcond=None)[0]
        cy_coef = np.linalg.lstsq(A, np.asarray(anchor_dy, dtype=np.float64), rcond=None)[0]
        tc_r = 0.5 * (tile_edges[:-1] + tile_edges[1:])
        tc_c = 0.5 * (tile_edges[:-1] + tile_edges[1:])
        gr_t, gc_t = np.meshgrid(tc_r, tc_c, indexing="ij")
        tx = 2.0 * gc_t / (grid_size - 1) - 1.0
        ty = 2.0 * gr_t / (grid_size - 1) - 1.0
        T = np.stack([np.ones_like(tx), tx, ty, tx * tx, tx * ty, ty * ty], axis=-1)
        prior_tx = T @ cx_coef
        prior_ty = T @ cy_coef
        dx_t = (best_dx + np.rint((prior_tx - best_dx) / module_px) * module_px).astype(np.float32)
        dy_t = (best_dy + np.rint((prior_ty - best_dy) / module_px) * module_px).astype(np.float32)
        dx_full = cv2.resize(dx_t, (grid_size, grid_size), interpolation=cv2.INTER_LINEAR)
        dy_full = cv2.resize(dy_t, (grid_size, grid_size), interpolation=cv2.INTER_LINEAR)
    else:
        def _unwrap_center(shift_grid: np.ndarray) -> np.ndarray:
            ang = 2.0 * np.pi * shift_grid / float(module_px)
            mid = n_tiles // 2
            u = np.unwrap(ang, axis=1)
            u = np.unwrap(u, axis=0)
            u -= np.round(u[:, mid : mid + 1] / (2.0 * np.pi)) * (2.0 * np.pi)
            u = np.unwrap(u, axis=0)
            u -= np.round(u[mid, mid] / (2.0 * np.pi)) * (2.0 * np.pi)
            return u * (float(module_px) / (2.0 * np.pi))

        dx_t = _unwrap_center(best_dx).astype(np.float32)
        dy_t = _unwrap_center(best_dy).astype(np.float32)
        dx_full = cv2.resize(dx_t, (grid_size, grid_size), interpolation=cv2.INTER_LINEAR)
        dy_full = cv2.resize(dy_t, (grid_size, grid_size), interpolation=cv2.INTER_LINEAR)
        if len(anchor_r) >= 3:
            ar = np.clip(np.rint(anchor_r).astype(np.int32), 0, grid_size - 1)
            ac = np.clip(np.rint(anchor_c).astype(np.int32), 0, grid_size - 1)
            dx_err = np.asarray(anchor_dx, dtype=np.float64) - dx_full[ar, ac]
            dy_err = np.asarray(anchor_dy, dtype=np.float64) - dy_full[ar, ac]
            dx_full += float(np.round(np.median(dx_err) / module_px) * module_px)
            dy_full += float(np.round(np.median(dy_err) / module_px) * module_px)

    dx_full = np.clip(dx_full, -1.5 * module_px, 1.5 * module_px)
    dy_full = np.clip(dy_full, -1.5 * module_px, 1.5 * module_px)

    gr, gc = np.meshgrid(
        np.arange(grid_size, dtype=np.float32),
        np.arange(grid_size, dtype=np.float32),
        indexing="ij",
    )
    cx_map = margin_px + (gc + 0.5) * module_px + dx_full
    cy_map = margin_px + (gr + 0.5) * module_px + dy_full

    r_px = max(0, int(sample_radius_px))
    offsets = range(-r_px, r_px + 1)
    acc = np.zeros((grid_size, grid_size, 3), dtype=np.float32)
    count = 0
    for oy in offsets:
        my = (cy_map + oy).astype(np.float32)
        for ox in offsets:
            mx = (cx_map + ox).astype(np.float32)
            acc += cv2.remap(
                canvas, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
            ).astype(np.float32)
            count += 1
    return acc / float(count), len(anchor_r)


def rectify_and_sample(
    image_rgb: np.ndarray,
    corners: np.ndarray,
    *,
    module_px: int = 10,
    margin_modules: int = 4,
    grid_size: int = GRID_SIZE,
) -> RectifiedGrid:
    canvas, margin_px = rectify_image(
        image_rgb,
        corners,
        module_px=module_px,
        margin_modules=margin_modules,
        grid_size=grid_size,
    )
    return sample_rectified(canvas, margin_px, module_px, grid_size)
