"""Illumination and colour-cast normalisation from known binary reference modules."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from xqr.constants import HEADER_BITS
from xqr.layout import CAT_HEADER, GridLayout


@dataclass
class SurfaceModel:
    white_coeffs: np.ndarray  # (3, 6)
    black_coeffs: np.ndarray  # (3, 6)
    n_white: int
    n_black: int
    white_inliers: int
    black_inliers: int
    white_rms: float
    black_rms: float


@dataclass
class NormalizationResult:
    normalized: np.ndarray  # (N, N, 3) float32
    white_surface: np.ndarray  # (N, N, 3)
    black_surface: np.ndarray  # (N, N, 3)
    model: SurfaceModel


def design_matrix(rows: np.ndarray, cols: np.ndarray, grid_size: int) -> np.ndarray:
    """Quadratic basis in normalised cell coordinates."""
    x = 2.0 * np.asarray(cols, dtype=np.float64) / (grid_size - 1) - 1.0
    y = 2.0 * np.asarray(rows, dtype=np.float64) / (grid_size - 1) - 1.0
    return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=-1)


def _robust_fit(features: np.ndarray, values: np.ndarray) -> tuple[np.ndarray, int, float]:
    """Fit each RGB channel with iterative sigma clipping."""
    n, d = features.shape
    coeffs = np.zeros((3, d), dtype=np.float64)
    inlier_mask = np.ones(n, dtype=bool)
    for channel in range(3):
        y = values[:, channel].astype(np.float64)
        mask = np.ones(n, dtype=bool)
        coef = np.linalg.lstsq(features, y, rcond=None)[0]
        for _ in range(4):
            residual = y - features @ coef
            med = float(np.median(residual))
            mad = float(np.median(np.abs(residual - med)))
            scale = max(1.4826 * mad, 4.0)
            new_mask = np.abs(residual - med) <= max(3.0 * scale, 12.0)
            if new_mask.sum() < max(6, int(0.25 * n)):
                break
            if np.array_equal(new_mask, mask):
                mask = new_mask
                break
            mask = new_mask
            coef = np.linalg.lstsq(features[mask], y[mask], rcond=None)[0]
        coeffs[channel] = coef
        inlier_mask &= mask
    residual = values.astype(np.float64) - features @ coeffs.T
    rms = float(np.sqrt(np.mean(residual[inlier_mask] ** 2))) if inlier_mask.any() else float("nan")
    return coeffs, int(inlier_mask.sum()), rms


def fit_surface_model(
    module_rgb: np.ndarray,
    layout: GridLayout,
    header_bits: list[int],
    quiet_zone_rgb: np.ndarray | None = None,
    quiet_zone_coords: np.ndarray | None = None,
) -> SurfaceModel:
    n = layout.size
    rows: list[float] = []
    cols: list[float] = []
    values: list[np.ndarray] = []
    labels: list[int] = []  # 0 = white, 1 = black

    known = layout.known_binary
    rr, cc = np.where(known >= 0)
    for r, c in zip(rr.tolist(), cc.tolist()):
        rows.append(float(r))
        cols.append(float(c))
        values.append(module_rgb[r, c])
        labels.append(int(known[r, c]))

    # Header cells (four repeated copies of the 128 header bits).
    for coords in layout.header_coords:
        for bit_index, (r, c) in enumerate(coords):
            rows.append(float(r))
            cols.append(float(c))
            values.append(module_rgb[r, c])
            labels.append(int(header_bits[bit_index]))

    # Quiet-zone white references.
    if quiet_zone_rgb is not None and quiet_zone_coords is not None and len(quiet_zone_rgb):
        for (r, c), value in zip(quiet_zone_coords, quiet_zone_rgb):
            rows.append(float(r))
            cols.append(float(c))
            values.append(value)
            labels.append(0)

    rows_arr = np.asarray(rows, dtype=np.float64)
    cols_arr = np.asarray(cols, dtype=np.float64)
    values_arr = np.asarray(values, dtype=np.float64)
    labels_arr = np.asarray(labels, dtype=np.int32)
    features = design_matrix(rows_arr, cols_arr, n)

    white_mask = labels_arr == 0
    black_mask = labels_arr == 1
    if white_mask.sum() < 6 or black_mask.sum() < 6:
        raise ValueError("not enough white/black reference modules to fit illumination")

    white_coeffs, white_inliers, white_rms = _robust_fit(features[white_mask], values_arr[white_mask])
    black_coeffs, black_inliers, black_rms = _robust_fit(features[black_mask], values_arr[black_mask])
    return SurfaceModel(
        white_coeffs=white_coeffs,
        black_coeffs=black_coeffs,
        n_white=int(white_mask.sum()),
        n_black=int(black_mask.sum()),
        white_inliers=white_inliers,
        black_inliers=black_inliers,
        white_rms=white_rms,
        black_rms=black_rms,
    )


def apply_normalization(module_rgb: np.ndarray, layout: GridLayout, model: SurfaceModel) -> NormalizationResult:
    n = layout.size
    grid_r, grid_c = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    features = design_matrix(grid_r.reshape(-1), grid_c.reshape(-1), n)
    white = (features @ model.white_coeffs.T).reshape(n, n, 3)
    black = (features @ model.black_coeffs.T).reshape(n, n, 3)
    denom = np.maximum(white - black, 8.0)
    normalized = (module_rgb.astype(np.float64) - black) / denom
    return NormalizationResult(
        normalized=normalized.astype(np.float32),
        white_surface=white.astype(np.float32),
        black_surface=black.astype(np.float32),
        model=model,
    )
