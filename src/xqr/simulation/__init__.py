"""Simulated camera degradation transforms (always labelled 'Simulated')."""

from xqr.simulation.degrade import (
    apply_brightness_contrast,
    apply_color_cast,
    apply_desaturation,
    apply_gaussian_blur,
    apply_gaussian_noise,
    apply_illumination_gradient,
    apply_jpeg,
    apply_motion_blur,
    apply_perspective,
    apply_resample,
    apply_salt_pepper,
    apply_simulated_camera,
)

__all__ = [
    "apply_brightness_contrast",
    "apply_color_cast",
    "apply_desaturation",
    "apply_gaussian_blur",
    "apply_gaussian_noise",
    "apply_illumination_gradient",
    "apply_jpeg",
    "apply_motion_blur",
    "apply_perspective",
    "apply_resample",
    "apply_salt_pepper",
    "apply_simulated_camera",
]
