"""Feature extraction, palette calibration and soft symbol classification."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from xqr.constants import KIND_BINARY, KIND_COLOR, KIND_GRAYSCALE
from xqr.layout import GridLayout


@dataclass
class StateClassifier:
    kind: str
    states: int
    centroids: np.ndarray  # (states, D)
    feature_names: tuple[str, ...]
    state_spacing: float
    color_space: str = "lab"

    def classify(self, features: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (nearest_state, margin, confidence) for features of shape (..., D)."""
        flat = features.reshape(-1, features.shape[-1]).astype(np.float64)
        diff = flat[:, None, :] - self.centroids[None, :, :]
        dist = np.sqrt(np.sum(diff * diff, axis=2))
        order = np.argsort(dist, axis=1)
        nearest = order[:, 0]
        d1 = dist[np.arange(len(flat)), order[:, 0]]
        d2 = dist[np.arange(len(flat)), order[:, 1]] if self.states > 1 else d1
        margin = d2 - d1
        confidence = margin / max(self.state_spacing, 1e-9)
        shape = features.shape[:-1]
        return (
            nearest.reshape(shape).astype(np.int16),
            margin.reshape(shape).astype(np.float32),
            confidence.reshape(shape).astype(np.float32),
        )


def lab_from_normalized_rgb(norm_rgb: np.ndarray) -> np.ndarray:
    """Convert normalised [0,1] sRGB float array to OpenCV CIELAB float32."""
    arr = np.clip(norm_rgb, 0.0, 1.0).astype(np.float32)
    if arr.ndim == 2:
        arr = np.repeat(arr[..., None], 3, axis=2)
    return cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)


def _non_shape_features(normalized_rgb: np.ndarray, kind: str, color_space: str = "lab") -> tuple[np.ndarray, tuple[str, ...]]:
    if kind in (KIND_GRAYSCALE, KIND_BINARY):
        gray = normalized_rgb.astype(np.float32).mean(axis=2, keepdims=True)
        return gray, ("gray",)
    if kind == KIND_COLOR:
        if color_space == "rgb":
            return normalized_rgb.astype(np.float32), ("R", "G", "B")
        lab = lab_from_normalized_rgb(normalized_rgb)
        return lab, ("L", "a", "b")
    raise ValueError(f"not a non-shape kind: {kind}")


def fit_state_classifier(
    normalized_rgb: np.ndarray,
    layout: GridLayout,
    kind: str,
    color_space: str = "lab",
) -> StateClassifier:
    """Fit per-state centroids from the known calibration strip."""
    features_grid, names = _non_shape_features(normalized_rgb, kind, color_space)
    centroids = []
    for state in range(layout.states):
        coords = layout.calibration_coords[state]
        vals = np.array([features_grid[r, c] for r, c in coords], dtype=np.float64)
        centroids.append(np.median(vals, axis=0))
    centroids_arr = np.asarray(centroids, dtype=np.float64)
    # State spacing: median distance between each centroid and its nearest neighbour.
    diff = centroids_arr[:, None, :] - centroids_arr[None, :, :]
    dist = np.sqrt(np.sum(diff * diff, axis=2))
    np.fill_diagonal(dist, np.inf)
    spacing = float(np.median(np.min(dist, axis=1))) if layout.states > 1 else 1.0
    return StateClassifier(
        kind=kind,
        states=layout.states,
        centroids=centroids_arr,
        feature_names=names,
        state_spacing=max(spacing, 1e-9),
        color_space=color_space,
    )


def classify_non_shape_grid(
    normalized_rgb: np.ndarray,
    classifier: StateClassifier,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Classify every grid cell. Returns state grid, margin, confidence, features."""
    features, _ = _non_shape_features(normalized_rgb, classifier.kind, classifier.color_space)
    nearest, margin, confidence = classifier.classify(features)
    return nearest, margin, confidence, features


def classify_shape_features(
    centroids: np.ndarray,
    state_spacing: float,
    transform,
    features: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Standalone nearest-centroid classifier used by the shape pipeline."""
    x = transform(features.astype(np.float64))
    diff = x[:, None, :] - centroids[None, :, :]
    dist = np.sqrt(np.sum(diff * diff, axis=2))
    order = np.argsort(dist, axis=1)
    d1 = dist[np.arange(len(x)), order[:, 0]]
    d2 = dist[np.arange(len(x)), order[:, 1]] if centroids.shape[0] > 1 else d1
    margin = d2 - d1
    confidence = margin / max(state_spacing, 1e-9)
    return order[:, 0].astype(np.int16), margin.astype(np.float32), confidence.astype(np.float32)
