"""Core constants for the XQR Version 40-sized research format."""

from __future__ import annotations

GRID_SIZE = 177
QUIET_ZONE = 4

# Custom XQR format geometry (all indices are 0-based module coordinates).
FINDER_ORIGINS = ((0, 0), (0, GRID_SIZE - 7), (GRID_SIZE - 7, 0))
FINDER_SIZE = 7

# Sparse alignment pattern centres (3x3 grid, finder corners removed).
ALIGNMENT_CENTERS = ((6, 88), (88, 6), (88, 88), (88, 170), (170, 88), (170, 170))
ALIGNMENT_SIZE = 5

# Binary format header: 16 bytes, repeated in four rows of 128 modules.
HEADER_ROWS = 4
HEADER_BYTES = 16
HEADER_BITS = HEADER_BYTES * 8
HEADER_ROW0 = 9
HEADER_COL0 = 8

# Calibration strip: two rows, four repeats of each state.
CALIBRATION_ROW0 = 13
CALIBRATION_REPEATS = 4

# Version of the custom container format.
FORMAT_VERSION = 1

# Symbol kinds (names used by the API; ids used in the binary header).
KIND_BINARY = "binary"
KIND_GRAYSCALE = "grayscale"
KIND_COLOR = "color"
KIND_SHAPE = "shape"
KIND_HYBRID = "hybrid"
KIND_NAMES = {
    0: KIND_BINARY,
    1: KIND_GRAYSCALE,
    2: KIND_COLOR,
    3: KIND_SHAPE,
    4: KIND_HYBRID,
}
KIND_IDS = {v: k for k, v in KIND_NAMES.items()}

# Hybrid mode: shape geometry (0..3) x 2 foreground tones (black / mid-gray).
HYBRID_TONES: tuple[tuple[int, int, int], tuple[int, int, int]] = (
    (0, 0, 0),
    (128, 128, 128),
)

# Compression identifiers stored in the header.
COMPRESSION_NONE = 0
COMPRESSION_DEFLATE = 1
COMPRESSION_ZSTD = 2
COMPRESSION_BROTLI = 3
COMPRESSION_LZMA2 = 4
COMPRESSION_NAMES = {
    COMPRESSION_NONE: "none",
    COMPRESSION_DEFLATE: "deflate",
    COMPRESSION_ZSTD: "zstd",
    COMPRESSION_BROTLI: "brotli",
    COMPRESSION_LZMA2: "lzma2",
}
COMPRESSION_IDS = {v: k for k, v in COMPRESSION_NAMES.items()}

# ECC / block limits.
RS_MAX_CODEWORD = 255
MAX_DATA_BLOCK = 120
MAX_ECC_PERCENT = 50
