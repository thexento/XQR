"""Finder-pattern detection and grid localisation for XQR images."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import cv2
import numpy as np

from xqr.constants import ALIGNMENT_CENTERS, GRID_SIZE


@dataclass(frozen=True)
class Candidate:
    cx: float
    cy: float
    area: float
    aspect: float
    inner_ratio: float
    size: float


@dataclass(frozen=True)
class FinderDetection:
    centers: np.ndarray  # shape (3,2): top-left, top-right, bottom-left
    method: str
    score: float


@dataclass(frozen=True)
class GridCorners:
    """Outer corners of the 177x177 module grid, ordered TL, TR, BR, BL."""

    corners: np.ndarray  # shape (4,2)
    method: str


def _contour_candidates(binary_dark: np.ndarray) -> list[Candidate]:
    contours, hierarchy = cv2.findContours(binary_dark, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    if hierarchy is None or not contours:
        return []
    hier = hierarchy[0]
    candidates: list[Candidate] = []
    for i, contour in enumerate(contours):
        child = int(hier[i][2])
        if child < 0:
            continue
        grand = int(hier[child][2])
        if grand < 0:
            continue
        outer_area = float(cv2.contourArea(contour))
        child_area = float(cv2.contourArea(contours[child]))
        grand_area = float(cv2.contourArea(contours[grand]))
        if outer_area < 12.0:
            continue
        inner_ratio = grand_area / outer_area
        child_ratio = child_area / outer_area
        if not (0.06 <= inner_ratio <= 0.62):
            continue
        if not (0.20 <= child_ratio <= 0.88):
            continue
        rect = cv2.minAreaRect(contour)
        rw, rh = rect[1]
        if rw <= 0 or rh <= 0:
            continue
        aspect = min(rw, rh) / max(rw, rh)
        if aspect < 0.42:
            continue
        moments = cv2.moments(contour)
        if moments["m00"] <= 0:
            continue
        candidates.append(
            Candidate(
                cx=moments["m10"] / moments["m00"] + 0.5,
                cy=moments["m01"] / moments["m00"] + 0.5,
                area=outer_area,
                aspect=aspect,
                inner_ratio=inner_ratio,
                size=float(np.sqrt(outer_area)),
            )
        )
    return candidates


def _dedupe(candidates: list[Candidate], distance_factor: float = 0.6) -> list[Candidate]:
    """Cluster detections from multiple thresholds and average their centres."""
    ordered = sorted(candidates, key=lambda c: c.area, reverse=True)
    clusters: list[list[Candidate]] = []
    for cand in ordered:
        placed = False
        for cluster in clusters:
            ref = cluster[0]
            dist = float(np.hypot(cand.cx - ref.cx, cand.cy - ref.cy))
            if dist < distance_factor * min(cand.size, ref.size):
                cluster.append(cand)
                placed = True
                break
        if not placed:
            clusters.append([cand])
    merged: list[Candidate] = []
    for cluster in clusters:
        weights = np.array([c.area for c in cluster], dtype=np.float64)
        weights /= weights.sum()
        merged.append(
            Candidate(
                cx=float(sum(w * c.cx for w, c in zip(weights, cluster))),
                cy=float(sum(w * c.cy for w, c in zip(weights, cluster))),
                area=float(np.mean([c.area for c in cluster])),
                aspect=float(np.mean([c.aspect for c in cluster])),
                inner_ratio=float(np.mean([c.inner_ratio for c in cluster])),
                size=float(np.mean([c.size for c in cluster])),
            )
        )
    return sorted(merged, key=lambda c: c.area, reverse=True)


def _order_finders(points: list[np.ndarray]) -> np.ndarray:
    p = [np.asarray(pt, dtype=np.float64) for pt in points]
    d = [
        (float(np.linalg.norm(p[0] - p[1])), 0, 1),
        (float(np.linalg.norm(p[0] - p[2])), 0, 2),
        (float(np.linalg.norm(p[1] - p[2])), 1, 2),
    ]
    d.sort(reverse=True)
    _, a, b = d[0]
    tl = 3 - a - b
    v1 = p[a] - p[tl]
    v2 = p[b] - p[tl]
    cross = v1[0] * v2[1] - v1[1] * v2[0]
    if cross > 0:
        tr, bl = a, b
    else:
        tr, bl = b, a
    return np.array([p[tl], p[tr], p[bl]], dtype=np.float64)


def choose_finder_triplet(candidates: list[Candidate], image_area: float) -> tuple[np.ndarray, float] | None:
    if len(candidates) < 3:
        return None
    best: tuple[float, np.ndarray] | None = None
    # Large candidates are finders; keep the search bounded.
    pool = sorted(candidates, key=lambda c: c.area, reverse=True)[:14]
    for combo in combinations(pool, 3):
        pts = np.array([[c.cx, c.cy] for c in combo], dtype=np.float64)
        v1 = pts[1] - pts[0]
        v2 = pts[2] - pts[0]
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        tri_area = abs(cross) * 0.5
        if tri_area < 0.01 * image_area:
            continue
        if tri_area > 0.75 * image_area:
            continue
        # Sort sides and test right-isosceles-like shape (loose enough for perspective).
        sides = sorted(
            [
                float(np.linalg.norm(pts[0] - pts[1])),
                float(np.linalg.norm(pts[0] - pts[2])),
                float(np.linalg.norm(pts[1] - pts[2])),
            ]
        )
        if sides[0] <= 0:
            continue
        ratio_legs = sides[0] / sides[1]
        ratio_hyp = sides[2] / sides[1]
        if not (0.45 <= ratio_legs <= 2.2):
            continue
        if not (1.0 <= ratio_hyp <= 2.0):
            continue
        # Dot product at each vertex; the right angle should be near one vertex.
        cosines = []
        for idx in range(3):
            a = pts[(idx + 1) % 3] - pts[idx]
            b = pts[(idx + 2) % 3] - pts[idx]
            denom = np.linalg.norm(a) * np.linalg.norm(b)
            if denom > 0:
                cosines.append(abs(float(np.dot(a, b) / denom)))
        best_cos = min(cosines)
        if best_cos > 0.55:
            continue
        areas = np.array([c.area for c in combo])
        size_factor = float(areas.min() / areas.max())
        aspect_factor = float(np.mean([c.aspect for c in combo]))
        shape_factor = 1.0 / (1.0 + best_cos)
        score = (tri_area / image_area) * size_factor * aspect_factor * shape_factor
        ordered = _order_finders(list(pts))
        if best is None or score > best[0]:
            best = (score, ordered)
    if best is None:
        return None
    return best[1], best[0]


def _threshold_variants(gray: np.ndarray) -> list[tuple[str, np.ndarray]]:
    variants: list[tuple[str, np.ndarray]] = []
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    _, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    variants.append(("otsu", otsu))
    h, w = gray.shape
    for block in (31, 61, 101):
        b = min(block, (min(h, w) // 2) * 2 - 1)
        if b < 3:
            continue
        adaptive = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, b, 5
        )
        variants.append((f"adaptive{b}", adaptive))
    _, fixed = cv2.threshold(blurred, 127, 255, cv2.THRESH_BINARY_INV)
    variants.append(("fixed127", fixed))
    return variants


def detect_finders(image_rgb: np.ndarray) -> FinderDetection | None:
    """Detect the three 7x7 finder patterns. Returns order TL, TR, BL."""
    if image_rgb.ndim == 2:
        gray = image_rgb
    else:
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    # Downscale very large images for contour detection speed, keeping coordinates.
    h, w = gray.shape
    scale = 1.0
    max_side = 1800
    if max(h, w) > max_side:
        scale = max_side / float(max(h, w))
        gray = cv2.resize(gray, (int(round(w * scale)), int(round(h * scale))), interpolation=cv2.INTER_AREA)
    image_area = float(gray.shape[0] * gray.shape[1])
    all_candidates: list[Candidate] = []
    for _name, binary in _threshold_variants(gray):
        all_candidates.extend(_contour_candidates(binary))
    if not all_candidates:
        return None
    candidates = _dedupe(all_candidates)
    result = choose_finder_triplet(candidates, image_area)
    if result is None:
        return None
    centers, score = result
    centers = centers / scale
    return FinderDetection(centers=centers, method="finder-contours", score=float(score))


def _quad_from_mask(mask: np.ndarray) -> np.ndarray | None:
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(contour)
    if area < 0.02 * mask.shape[0] * mask.shape[1]:
        return None
    hull = cv2.convexHull(contour)
    peri = cv2.arcLength(hull, True)
    approx = cv2.approxPolyDP(hull, 0.02 * peri, True)
    if len(approx) == 4:
        return approx.reshape(4, 2).astype(np.float64)
    rect = cv2.minAreaRect(contour)
    box = cv2.boxPoints(rect)
    return box.astype(np.float64)


def _order_quad(points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64)
    s = pts.sum(axis=1)
    d = pts[:, 0] - pts[:, 1]
    tl = pts[int(np.argmin(s))]
    br = pts[int(np.argmax(s))]
    tr = pts[int(np.argmax(d))]
    bl = pts[int(np.argmin(d))]
    return np.array([tl, tr, br, bl], dtype=np.float64)


def detect_grid_corners_fallback(image_rgb: np.ndarray) -> GridCorners | None:
    """Fallback for clean, axis-aligned images: locate the non-white body bbox."""
    if image_rgb.ndim == 2:
        gray = image_rgb
    else:
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    # Non-white pixels: use a fixed high threshold; quiet zone is pure white.
    mask = (gray < 245).astype(np.uint8) * 255
    ys, xs = np.where(mask > 0)
    if len(xs) < 100:
        return None
    x0, x1 = float(xs.min()), float(xs.max())
    y0, y1 = float(ys.min()), float(ys.max())
    corners = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.float64)
    return GridCorners(corners=_order_quad(corners), method="bbox-fallback")


def grid_corners_from_finders(centers: np.ndarray, grid_size: int = GRID_SIZE) -> np.ndarray:
    """Estimate outer grid corners from ordered finder centres.

    Finder centres are at module coordinates (3.5, 3.5), (grid_size-3.5, 3.5),
    (3.5, grid_size-3.5). The fourth (bottom-right) finder centre is estimated
    by the parallelogram completion, then the outer corners are extrapolated
    by the 3.5-module finder-centre offset.
    """
    tl, tr, bl = np.asarray(centers, dtype=np.float64)
    br = tr + bl - tl
    # Map finder centres (in module coordinates) to image positions.
    src = np.array(
        [
            [3.5, 3.5],
            [grid_size - 3.5, 3.5],
            [grid_size - 3.5, grid_size - 3.5],
            [3.5, grid_size - 3.5],
        ],
        dtype=np.float32,
    )
    dst = np.array([tl, tr, br, bl], dtype=np.float32)
    homography = cv2.getPerspectiveTransform(src, dst)
    # Outer corners of the module grid in module coordinates are (0,0) and
    # (grid_size, grid_size); each module is the unit square [c,c+1]x[r,r+1].
    outer_src = np.array(
        [
            [0.0, 0.0],
            [float(grid_size), 0.0],
            [float(grid_size), float(grid_size)],
            [0.0, float(grid_size)],
        ],
        dtype=np.float32,
    ).reshape(-1, 1, 2)
    corners = cv2.perspectiveTransform(outer_src, homography).reshape(4, 2)
    return corners.astype(np.float64)


def _alignment_template(module_px: int) -> np.ndarray:
    """Return float32 5x5 alignment pattern template (black=0, white=255)."""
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


def refine_corners_with_alignment(
    image_rgb: np.ndarray,
    finder_centers: np.ndarray,
    initial_corners: np.ndarray,
    grid_size: int = GRID_SIZE,
) -> np.ndarray:
    """Refine outer grid corners under perspective using the 6 alignment patterns.

    Matches the 5x5 alignment template via zero-mean normalized cross-correlation
    (gain/offset invariant) in the coarsely rectified image, then solves a
    multi-point homography combining the 3 finder centres and high-confidence
    alignment detections.
    """
    if image_rgb.ndim == 3:
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    else:
        gray = image_rgb
    mpx = 4
    margin_m = 24
    margin_px = margin_m * mpx
    body = grid_size * mpx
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
    src = np.asarray(initial_corners, dtype=np.float32)
    h_fwd = cv2.getPerspectiveTransform(src, dst)
    h_inv = np.linalg.inv(h_fwd)
    canvas = cv2.warpPerspective(
        gray, h_fwd, (total, total), flags=cv2.INTER_LINEAR, borderValue=255
    )

    tmpl = _alignment_template(mpx)
    th, tw = tmpl.shape
    mod_pts: list[list[float]] = [
        [3.5, 3.5],
        [grid_size - 3.5, 3.5],
        [3.5, grid_size - 3.5],
    ]
    img_pts: list[list[float]] = [
        [float(finder_centers[0, 0]), float(finder_centers[0, 1])],
        [float(finder_centers[1, 0]), float(finder_centers[1, 1])],
        [float(finder_centers[2, 0]), float(finder_centers[2, 1])],
    ]

    # Search generously around BR (170,170), moderately around other alignment patterns.
    n_found = 0
    for rc, cc in ALIGNMENT_CENTERS:
        search_m = 22 if (rc > 100 and cc > 100) else 12
        cx = margin_px + (cc + 0.5) * mpx
        cy = margin_px + (rc + 0.5) * mpx
        half = search_m * mpx + th // 2
        x0 = max(0, int(round(cx - half)))
        y0 = max(0, int(round(cy - half)))
        x1 = min(total, int(round(cx + half)))
        y1 = min(total, int(round(cy + half)))
        if (x1 - x0) <= tw or (y1 - y0) <= th:
            continue
        roi = canvas[y0:y1, x0:x1].astype(np.float32)
        res = cv2.matchTemplate(roi, tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= 0.55:
            # Peak centre in canvas pixel-edge coordinates.
            px = x0 + max_loc[0] + tw * 0.5
            py = y0 + max_loc[1] + th * 0.5
            pt_img = cv2.perspectiveTransform(
                np.array([[[px, py]]], dtype=np.float32), h_inv
            ).reshape(2)
            mod_pts.append([float(cc + 0.5), float(rc + 0.5)])
            img_pts.append([float(pt_img[0]), float(pt_img[1])])
            n_found += 1

    if n_found < 1:
        return initial_corners

    mod_arr = np.asarray(mod_pts, dtype=np.float64)
    img_arr = np.asarray(img_pts, dtype=np.float64)
    h_ref, _ = cv2.findHomography(mod_arr, img_arr, method=0)
    if h_ref is None:
        return initial_corners
    outer_src = np.array(
        [
            [0.0, 0.0],
            [float(grid_size), 0.0],
            [float(grid_size), float(grid_size)],
            [0.0, float(grid_size)],
        ],
        dtype=np.float32,
    ).reshape(-1, 1, 2)
    refined = cv2.perspectiveTransform(outer_src, h_ref).reshape(4, 2).astype(np.float64)
    return _order_quad(refined)


def locate_grid(image_rgb: np.ndarray) -> tuple[GridCorners, FinderDetection | None]:
    """Locate the grid outer corners using finders (+ alignment refinement), falling back to a bbox."""
    detection = detect_finders(image_rgb)
    if detection is not None:
        corners = grid_corners_from_finders(detection.centers)
        corners = refine_corners_with_alignment(image_rgb, detection.centers, corners)
        return GridCorners(corners=_order_quad(corners), method=detection.method), detection
    fallback = detect_grid_corners_fallback(image_rgb)
    if fallback is None:
        raise ValueError("could not locate XQR grid (no finder patterns or content bbox)")
    return fallback, None
