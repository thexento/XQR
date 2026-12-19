"""XQR decoder package."""

from xqr.decoder.classify import (
    StateClassifier,
    classify_non_shape_grid,
    fit_state_classifier,
)
from xqr.decoder.detect import (
    FinderDetection,
    GridCorners,
    detect_finders,
    locate_grid,
)
from xqr.decoder.header import HeaderDecode, read_header_from_rgb
from xqr.decoder.pipeline import DecodeResult, decode_image
from xqr.decoder.rectify import RectifiedGrid, rectify_and_sample, rectify_image

__all__ = [
    "StateClassifier",
    "classify_non_shape_grid",
    "fit_state_classifier",
    "FinderDetection",
    "GridCorners",
    "detect_finders",
    "locate_grid",
    "HeaderDecode",
    "read_header_from_rgb",
    "DecodeResult",
    "decode_image",
    "RectifiedGrid",
    "rectify_and_sample",
    "rectify_image",
]
