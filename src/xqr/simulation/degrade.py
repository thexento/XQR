"""Seeded synthetic camera-degradation transforms for XQR benchmarking.

IMPORTANT: These transforms are software approximations ONLY. Every experiment
using them MUST be labelled ``Simulated`` — never ``Physically tested`` or
``Smartphone tested``.
"""

from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image


def apply_gaussian_blur(image: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0:
        return image.copy()
    k = max(3, int(round(sigma * 6)) | 1)
    return cv2.GaussianBlur(image, (k, k), sigmaX=sigma, sigmaY=sigma)


def apply_motion_blur(image: np.ndarray, length: int, angle_deg: float = 0.0) -> np.ndarray:
    if length <= 1:
        return image.copy()
    k = int(length) | 1
    kernel = np.zeros((k, k), dtype=np.float32)
    kernel[k // 2, :] = 1.0
    mat = cv2.getRotationMatrix2D((k / 2.0 - 0.5, k / 2.0 - 0.5), angle_deg, 1.0)
    kernel = cv2.warpAffine(kernel, mat, (k, k))
    s = kernel.sum()
    if s > 0:
        kernel /= s
    return cv2.filter2D(image, -1, kernel)


def apply_gaussian_noise(image: np.ndarray, sigma: float, *, seed: int = 0) -> np.ndarray:
    if sigma <= 0:
        return image.copy()
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, sigma, size=image.shape).astype(np.float32)
    return np.clip(image.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def apply_salt_pepper(image: np.ndarray, prob: float, *, seed: int = 0) -> np.ndarray:
    if prob <= 0:
        return image.copy()
    rng = np.random.default_rng(seed)
    out = image.copy()
    h, w = out.shape[:2]
    u = rng.random((h, w))
    out[u < prob * 0.5] = 0
    out[u > 1.0 - prob * 0.5] = 255
    return out


def apply_jpeg(image: np.ndarray, quality: int, *, subsampling: int = 2) -> np.ndarray:
    """Compress and decode via JPEG (subsampling=2 is 4:2:0, subsampling=0 is 4:4:4)."""
    q = int(np.clip(quality, 5, 100))
    buf = io.BytesIO()
    Image.fromarray(image, mode="RGB").save(buf, format="JPEG", quality=q, subsampling=subsampling)
    buf.seek(0)
    return np.array(Image.open(buf).convert("RGB"), dtype=np.uint8)


def apply_illumination_gradient(
    image: np.ndarray,
    strength: float,
    *,
    angle_deg: float = 35.0,
) -> np.ndarray:
    """Apply smooth linear brightness falloff (strength in [0, 0.8])."""
    if strength <= 0:
        return image.copy()
    h, w = image.shape[:2]
    yy, xx = np.meshgrid(np.linspace(-0.5, 0.5, h), np.linspace(-0.5, 0.5, w), indexing="ij")
    rad = np.deg2rad(angle_deg)
    proj = xx * np.cos(rad) + yy * np.sin(rad)
    proj = (proj - proj.min()) / max(1e-6, proj.max() - proj.min())
    gain = (1.0 - strength) + strength * proj
    return np.clip(image.astype(np.float32) * gain[..., None], 0, 255).astype(np.uint8)


def apply_color_cast(
    image: np.ndarray,
    strength: float,
    *,
    gains: tuple[float, float, float] = (1.15, 0.98, 0.82),
) -> np.ndarray:
    """Blend white-balance colour tint towards `gains` by factor `strength`."""
    if strength <= 0:
        return image.copy()
    g = 1.0 + strength * (np.array(gains, dtype=np.float32) - 1.0)
    return np.clip(image.astype(np.float32) * g[None, None, :], 0, 255).astype(np.uint8)


def apply_desaturation(image: np.ndarray, loss: float) -> np.ndarray:
    """Reduce colour saturation by fraction `loss` in [0, 1] (1 = grayscale)."""
    if loss <= 0:
        return image.copy()
    loss = float(np.clip(loss, 0.0, 1.0))
    f = image.astype(np.float32)
    gray = (0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2])[..., None]
    out = (1.0 - loss) * f + loss * gray
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_brightness_contrast(
    image: np.ndarray,
    *,
    contrast: float = 1.0,
    brightness: float = 0.0,
    gamma: float = 1.0,
) -> np.ndarray:
    f = np.clip(image.astype(np.float32) / 255.0, 0.0, 1.0)
    if gamma != 1.0:
        f = np.power(f, max(0.1, gamma))
    f = (f - 0.5) * contrast + 0.5 + brightness / 255.0
    return np.clip(f * 255.0, 0, 255).astype(np.uint8)


def apply_resample(image: np.ndarray, scale_factor: float) -> np.ndarray:
    """Downscale by `scale_factor` (<1) then resize back to original shape."""
    if scale_factor >= 1.0:
        return image.copy()
    h, w = image.shape[:2]
    nh = max(16, int(round(h * scale_factor)))
    nw = max(16, int(round(w * scale_factor)))
    small = cv2.resize(image, (nw, nh), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def apply_perspective(image: np.ndarray, strength: float, *, seed: int = 0) -> np.ndarray:
    """Apply perspective warp around the image on a light border."""
    if strength <= 0:
        return image.copy()
    h, w = image.shape[:2]
    pad = max(24, int(round(0.08 * max(h, w))))
    canvas = np.full((h + 2 * pad, w + 2 * pad, 3), 245, dtype=np.uint8)
    canvas[pad : pad + h, pad : pad + w] = image
    rng = np.random.default_rng(seed)
    max_shift = strength * min(h, w) * 0.12
    src = np.float32([[pad, pad], [pad + w, pad], [pad + w, pad + h], [pad, pad + h]])
    jitter = rng.uniform(-max_shift, max_shift, size=(4, 2)).astype(np.float32)
    dst = src + jitter
    mat = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(canvas, mat, (canvas.shape[1], canvas.shape[0]), borderValue=(245, 245, 245))


def apply_bayer_demosaic(image: np.ndarray, *, pattern: str = "RGGB") -> np.ndarray:
    """Simulate single-sensor Bayer CFA mosaicing followed by OpenCV demosaicing.

    Produces realistic chroma zippering / edge softening absent from pure RGB blurs.
    Always label results ``Simulated``.
    """
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("apply_bayer_demosaic expects an RGB image")
    h, w = image.shape[:2]
    # Ensure even dimensions for clean 2x2 Bayer cell tiling.
    hh = h - (h % 2)
    ww = w - (w % 2)
    rgb = image[:hh, :ww]
    bayer = np.empty((hh, ww), dtype=np.uint8)
    if pattern.upper() == "RGGB":
        bayer[0::2, 0::2] = rgb[0::2, 0::2, 0]  # R
        bayer[0::2, 1::2] = rgb[0::2, 1::2, 1]  # G
        bayer[1::2, 0::2] = rgb[1::2, 0::2, 1]  # G
        bayer[1::2, 1::2] = rgb[1::2, 1::2, 2]  # B
        # OpenCV naming flips R/B conventions: RGGB sensor -> COLOR_BayerBG2RGB.
        demosaiced = cv2.cvtColor(bayer, cv2.COLOR_BayerBG2RGB)
    elif pattern.upper() == "BGGR":
        bayer[0::2, 0::2] = rgb[0::2, 0::2, 2]  # B
        bayer[0::2, 1::2] = rgb[0::2, 1::2, 1]  # G
        bayer[1::2, 0::2] = rgb[1::2, 0::2, 1]  # G
        bayer[1::2, 1::2] = rgb[1::2, 1::2, 0]  # R
        demosaiced = cv2.cvtColor(bayer, cv2.COLOR_BayerRG2RGB)
    else:
        raise ValueError(f"unsupported Bayer pattern: {pattern!r}")
    if hh == h and ww == w:
        return demosaiced
    out = image.copy()
    out[:hh, :ww] = demosaiced
    return out


def apply_cmyk_gamut(image: np.ndarray, *, ink_limit: float = 0.88, desaturate: float = 0.12) -> np.ndarray:
    """Approximate CMYK print-gamut compression via Pillow RGB->CMYK->RGB round-trip.

    NOTE: Uses Pillow's generic uncalibrated conversion (NOT a device ICC profile)
    plus mild gamut attenuation to mimic typical matte inkjet/laser gamut loss.
    Always label results ``Simulated``.
    """
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("apply_cmyk_gamut expects an RGB image")
    cmyk = Image.fromarray(image, mode="RGB").convert("CMYK")
    arr = np.array(cmyk, dtype=np.float32) / 255.0
    # Soft per-ink cap mimicking total/max ink density compression on matte stock.
    arr = np.clip(arr * float(ink_limit), 0.0, 1.0)
    rgb = np.array(
        Image.fromarray((arr * 255.0).astype(np.uint8), mode="CMYK").convert("RGB"),
        dtype=np.uint8,
    )
    if desaturate > 0.0:
        rgb = apply_desaturation(rgb, desaturate)
    return rgb


def apply_simulated_camera(image: np.ndarray, severity: str = "mild", *, seed: int = 0) -> np.ndarray:
    """Composite simulated camera pipeline (labelled 'Simulated')."""
    presets = {
        "clean": dict(persp=0.0, grad=0.0, cast=0.0, desat=0.0, blur=0.0, noise=0.0, jpeg=0),
        "mild": dict(persp=0.20, grad=0.15, cast=0.25, desat=0.10, blur=0.45, noise=3.0, jpeg=85),
        "moderate": dict(persp=0.35, grad=0.28, cast=0.45, desat=0.20, blur=0.75, noise=6.0, jpeg=72),
        "severe": dict(persp=0.50, grad=0.40, cast=0.65, desat=0.35, blur=1.10, noise=10.0, jpeg=55),
    }
    if severity not in presets:
        raise ValueError(f"unknown severity {severity!r}; choose from {list(presets)}")
    p = presets[severity]
    out = image.copy()
    if p["persp"] > 0:
        out = apply_perspective(out, p["persp"], seed=seed)
    if p["grad"] > 0:
        out = apply_illumination_gradient(out, p["grad"])
    if p["cast"] > 0:
        out = apply_color_cast(out, p["cast"])
    if p["desat"] > 0:
        out = apply_desaturation(out, p["desat"])
    if p["blur"] > 0:
        out = apply_gaussian_blur(out, p["blur"])
    if p["noise"] > 0:
        out = apply_gaussian_noise(out, p["noise"], seed=seed + 1)
    if p["jpeg"] > 0:
        out = apply_jpeg(out, p["jpeg"], subsampling=2)
    return out
