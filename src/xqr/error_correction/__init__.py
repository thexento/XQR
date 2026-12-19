"""Reed-Solomon coding over GF(256)."""

from xqr.error_correction.gf256 import GF, GF256
from xqr.error_correction.reedsolomon import (
    RSDecodeResult,
    ReedSolomonError,
    rs_decode,
    rs_encode,
    rs_generator_poly,
    verify_parity,
)

__all__ = [
    "GF",
    "GF256",
    "RSDecodeResult",
    "ReedSolomonError",
    "rs_decode",
    "rs_encode",
    "rs_generator_poly",
    "verify_parity",
]
