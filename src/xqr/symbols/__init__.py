"""Symbol alphabets, palettes, packing and shape features."""

from xqr.symbols.mapping import (
    Packing,
    best_packing,
    capacity_bytes,
    choose_packing,
    pack_bytes,
    pack_bytes_with,
    unpack_bytes,
)
from xqr.symbols.palettes import (
    COLOR_PALETTES_MAXSEP,
    COLOR_PALETTES_PRINT,
    color_palette,
    grayscale_palette,
    palette_for,
    palette_info,
    rgb_to_lab,
)
from xqr.symbols.shapes import (
    SHAPE_NAMES,
    draw_shape,
    extract_shape_features,
    render_shape_patch,
    shape_feature_dim,
    shape_names,
)

__all__ = [
    "Packing",
    "best_packing",
    "capacity_bytes",
    "choose_packing",
    "pack_bytes",
    "pack_bytes_with",
    "unpack_bytes",
    "COLOR_PALETTES_MAXSEP",
    "COLOR_PALETTES_PRINT",
    "color_palette",
    "grayscale_palette",
    "palette_for",
    "palette_info",
    "rgb_to_lab",
    "SHAPE_NAMES",
    "draw_shape",
    "extract_shape_features",
    "render_shape_patch",
    "shape_feature_dim",
    "shape_names",
]
