"""XQR encoder package."""

from xqr.encoder.framing import (
    HeaderError,
    HeaderInfo,
    bits_to_bytes,
    bytes_to_bits,
    crc16_ccitt,
    decode_header_rows,
    majority_bits,
    pack_header,
    unpack_header,
)
from xqr.encoder.grid import CapacityError, EncodedSymbol, encode_payload

__all__ = [
    "CapacityError",
    "EncodedSymbol",
    "HeaderError",
    "HeaderInfo",
    "bits_to_bytes",
    "bytes_to_bits",
    "crc16_ccitt",
    "decode_header_rows",
    "encode_payload",
    "majority_bits",
    "pack_header",
    "unpack_header",
]
