"""Perspective rectification and module-grid sampling."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from xqr.constants import GRID_SIZE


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
