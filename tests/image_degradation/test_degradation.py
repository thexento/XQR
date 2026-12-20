"""Simulated image-degradation tests (all results labelled 'Simulated')."""

from __future__ import annotations

import os

import pytest

from xqr.decoder import decode_image
from xqr.encoder import encode_payload
from xqr.simulation import (
    apply_bayer_demosaic,
    apply_cmyk_gamut,
    apply_color_cast,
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


def test_grayscale_simulated_degradations():
    payload = os.urandom(1500)
    sym = encode_payload(payload, states=4, kind="grayscale", ecc_pct=20, compression="none", scale=6)

    for name, degraded in [
        ("blur_0.6", apply_gaussian_blur(sym.image, 0.6)),
        ("noise_6", apply_gaussian_noise(sym.image, 6.0, seed=1)),
        ("sp_0.002", apply_salt_pepper(sym.image, 0.002, seed=2)),
        ("jpeg_q75", apply_jpeg(sym.image, 75, subsampling=2)),
        ("illum_0.35", apply_illumination_gradient(sym.image, 0.35)),
        ("persp_0.3", apply_perspective(sym.image, 0.30, seed=3)),
        ("resample_0.75", apply_resample(sym.image, 0.75)),
        ("camera_mild", apply_simulated_camera(sym.image, "mild", seed=4)),
    ]:
        res = decode_image(degraded, truth=sym)
        assert res.success, f"grayscale N=4 failed under {name}: {res.error}"
        assert res.payload == payload


def test_color_simulated_degradations():
    payload = os.urandom(2000)
    sym = encode_payload(payload, states=6, kind="color", ecc_pct=20, compression="none", scale=6)

    for name, degraded in [
        ("jpeg_q80", apply_jpeg(sym.image, 80, subsampling=2)),
        ("cast_0.5", apply_color_cast(sym.image, 0.5)),
        ("illum_0.3", apply_illumination_gradient(sym.image, 0.30)),
        ("camera_mild", apply_simulated_camera(sym.image, "mild", seed=5)),
    ]:
        res = decode_image(degraded, truth=sym)
        assert res.success, f"color N=6 failed under {name}: {res.error}"
        assert res.payload == payload


def test_severe_degradation_fails_explicitly():
    payload = os.urandom(2000)
    sym = encode_payload(payload, states=8, kind="grayscale", ecc_pct=15, compression="none", scale=4)
    # Extreme blur destroys all 8 grayscale levels -> must fail explicitly (no false success).
    destroyed = apply_gaussian_blur(sym.image, 6.0)
    res = decode_image(destroyed)
    assert res.success is False
    assert res.error is not None
    assert res.payload is None


@pytest.mark.slow
def test_shape_simulated_mild_noise():
    payload = b"Shape degradation test! " * 30
    sym = encode_payload(payload, states=4, kind="shape", ecc_pct=20, scale=12)
    degraded = apply_gaussian_noise(sym.image, 4.0, seed=7)
    res = decode_image(degraded, truth=sym)
    assert res.success, res.error
    assert res.payload == payload


def test_bayer_cmyk_and_motion_blur_transforms():
    import numpy as np

    red = np.zeros((16, 16, 3), dtype=np.uint8)
    red[..., 0] = 255
    dem = apply_bayer_demosaic(red, pattern="RGGB")
    assert dem.shape == red.shape
    assert dem[8, 8, 0] == 255 and dem[8, 8, 2] == 0

    cmyk = apply_cmyk_gamut(red)
    assert cmyk.shape == red.shape
    assert cmyk[8, 8, 0] < 255 and cmyk[8, 8, 1] > 0  # gamut attenuation

    mb = apply_motion_blur(red, length=3, angle_deg=0.0)
    assert mb.shape == red.shape

