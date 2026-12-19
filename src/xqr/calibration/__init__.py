"""Calibration helpers: illumination/colour-cast surfaces and palette fitting."""

from xqr.calibration.surface import (
    NormalizationResult,
    SurfaceModel,
    apply_normalization,
    design_matrix,
    fit_surface_model,
)

__all__ = [
    "NormalizationResult",
    "SurfaceModel",
    "apply_normalization",
    "design_matrix",
    "fit_surface_model",
]
