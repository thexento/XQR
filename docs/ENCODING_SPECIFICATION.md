# XQR Encoding Specification (Format Version 1)

> Status: Experimental research specification (`FORMAT_VERSION = 1`, release `v0.9.3`).

## 1. Grid Geometry

- Symbol size: **177 × 177** modules (same outer module grid as QR Version 40).
- Quiet zone: **4 modules** of solid white `(255, 255, 255)` on all four sides (default; configurable).
- Coordinate convention: module `(r, c)` with `0 ≤ r, c < 177` occupies the unit square `[c, c+1] × [r, r+1]`.

### Function patterns (all binary black/white)

| Pattern | Placement | Count | Notes |
|---|---|---:|---|
| Finder patterns | 7×7 at origins `(0, 0)`, `(0, 170)`, `(170, 0)` | 147 | Standard QR 1:1:3:1:1 rings. Centres at `(3.5, 3.5)`, `(173.5, 3.5)`, `(3.5, 173.5)`. |
| Separators | 1-module white strip on inner sides of each finder | 45 | Always white (`0`). |
| Timing patterns | Row `6` and column `6`, indices `8..168` | 312 | Alternating: black (`1`) when index is even. Count is after alignment overwrite. |
| Alignment patterns | Six 5×5 patterns centred at `(6,88)`, `(88,6)`, `(88,88)`, `(88,170)`, `(170,88)`, `(170,170)` | 150 | Black outer ring, white inner ring, black centre. Allowed to overwrite timing. |
| Header block | Rows `9..12`, cols `8..135` | 512 | 4 identical copies of the 16-byte (128-bit) binary header, MSB-first per byte. |
| Calibration strip | Rows `13..14`, cols `8..(8 + 4N - 1)` | `8N` | 4 repeats of every state `0..N-1` in both rows: col `8 + rep*N + state`. |
| Data modules | All remaining cells, assigned row-major | `M(N)` | `M(N) = 31,329 - 1,166 - 8N = 30,163 - 8N`. |

Total modules check: `147 + 45 + 312 + 150 + 512 = 1,166` fixed modules, plus `8N` calibration modules, plus `30,163 - 8N` data modules = `31,329 = 177 × 177`.

Exact data module counts:

| `N` | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 12 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M(N)` | 30,147 | 30,139 | 30,131 | 30,123 | 30,115 | 30,107 | 30,099 | 30,091 | 30,083 | 30,067 | 30,035 |

## 2. Binary Header (16 Bytes)

Repeated across 4 rows (rows 9–12, cols 8–135). Black = `1`, White = `0`, MSB-first per byte.

| Byte offset | Size | Field | Encoding / Valid range |
|---:|---:|---|---|
| 0–1 | 2 | Magic | ASCII `b"XQ"` (`0x58 0x51`) |
| 2 | 1 | Kind & Version | High nibble: `kind_id` (`0..4`); low nibble: `FORMAT_VERSION` (`1`) |
| 3 | 1 | States `N` | uint8 (`2..255`; kind-specific limits below) |
| 4 | 1 | ECC percent | uint8 (`0..50`) |
| 5 | 1 | Compression ID | `0=none`, `1=deflate`, `2=zstd`, `3=brotli`, `4=lzma2` |
| 6 | 1 | Flags | Reserved (`0`) |
| 7 | 1 | Reserved | `0` |
| 8–9 | 2 | `original_len` | Big-endian uint16 (max `65,535` bytes) |
| 10–11 | 2 | `compressed_len` | Big-endian uint16 (max `65,535` bytes) |
| 12–13 | 2 | `payload_crc16` | CRC-16/CCITT-FALSE over **uncompressed** payload |
| 14–15 | 2 | `header_crc16` | CRC-16/CCITT-FALSE over header bytes `0..13` |

### CRC-16/CCITT-FALSE parameters
- Polynomial: `0x1021`
- Initial value: `0xFFFF`
- Input/output reflection: none
- Final XOR: `0x0000`
- Check vector: `crc16_ccitt(b"123456789") == 0x29B1`.

## 3. Symbol Kinds (`kind_id`)

| ID | Name | Valid `N` | Rendering |
|---:|---|---|---|
| `0` | `binary` | `2` | Pure black `(0,0,0)` and white `(255,255,255)` |
| `1` | `grayscale` | `>= 2` | Linearly spaced sRGB grey `round(i * 255 / (N - 1))` |
| `2` | `color` | `2..8` | Hardcoded palette family (`print` default, or `maxsep`) |
| `3` | `shape` | `2..4` | Black glyph on white cell: square, circle, triangle, diamond |
| `4` | `hybrid` | `4, 6, 8` | `shape_idx = state // 2` (2..4 shapes) × `tone_idx = state % 2` (`(0,0,0)` or `(128,128,128)`) |

### Colour palettes (`sRGB uint8`, `N=8` shown)

- **`print` (default)**: `(0,0,0)`, `(255,255,255)`, `(220,40,40)`, `(30,160,70)`, `(40,70,200)`, `(40,180,200)`, `(220,60,170)`, `(240,205,40)`.
- **`maxsep`**: `(0,0,0)`, `(255,255,255)`, `(0,0,255)`, `(0,255,0)`, `(255,0,0)`, `(255,64,192)`, `(255,192,0)`, `(0,128,255)`.

### Shape glyph geometry (normalized cell coordinates `[0,1] × [0,1]`)

- `0` (`square`): side `0.60`, centred.
- `1` (`circle`): radius `0.34`, centred.
- `2` (`triangle`): vertices `(0.50, 0.09)`, `(0.06, 0.91)`, `(0.94, 0.91)`.
- `3` (`diamond`): vertices `(0.50, 0.075)`, `(0.925, 0.50)`, `(0.50, 0.925)`, `(0.075, 0.50)`.

All shapes are drawn filled with OpenCV `LINE_AA`.

## 4. Compression Codecs

| ID | Name | Parameters |
|---:|---|---|
| 0 | `none` | Uncompressed raw bytes |
| 1 | `deflate` | `zlib.compress(data, level=9)` |
| 2 | `zstd` | `zstandard.ZstdCompressor(level=3)` |
| 3 | `brotli` | `brotli.compress(data, quality=6)` |
| 4 | `lzma2` | Raw LZMA2 filter (`lzma.FILTER_LZMA2`, `preset=6`) |

In `compression="auto"` mode, the encoder measures all installed codecs and selects the one producing the smallest compressed byte length (preferring `none` on ties).

## 5. Exact Block Symbol Packing

For an alphabet of `N` states and `M` data modules:

- Choose integer block length `k ∈ [1, min(32, M)]` and bit count `b = floor(log2(N^k))` to maximise whole bytes `floor(floor(M / k) * b / 8)`.
- Ties break toward higher rate `b / k`, then smaller `k`.
- Input stream bytes are viewed as a big-endian bitstring, partitioned into `b`-bit chunks (the final chunk is low-order zero-padded).
- Each chunk `v < 2^b ≤ N^k` is expanded to `k` base-`N` digits (MSB digit first).
- Unused trailing data modules are set to state `0`.

## 6. Reed–Solomon Error Correction & Interleaving

- Field: `GF(2^8)` with primitive polynomial `x^8 + x^4 + x^3 + x^2 + 1` (`0x11D`), generator `α = 2`.
- Generator polynomial for `nsym` parity symbols: `g(x) = ∏_{i=0}^{nsym-1} (x - α^i)` (matches ISO/IEC 18004 QR generator; degree 10 log-α coefficients `[0, 251, 67, 46, 61, 118, 70, 64, 94, 32, 45]`).
- Systematic codeword: parity bytes appended to data bytes.
- Block geometry for total whole bytes `T` and integer `ecc_pct ∈ [0, 50]`:
  - `P = (T * ecc_pct + 50) // 100`
  - `D = T - P`
  - `B = max(1, ceil(D / 120))`
  - Data blocks `D_0..D_{B-1}` differ by at most 1 byte and sum to `D`.
  - Parity blocks `P_0..P_{B-1}` differ by at most 1 byte and sum to `P`.
  - Constraint: `max(D_i + P_i) ≤ 255`.
- Interleaving order: all data bytes round-robin across blocks (`byte 0` of block `0..B-1`, `byte 1` of block `0..B-1`, ...), followed by all parity bytes round-robin across blocks.

## 7. Size Limits

- Header `original_len` and `compressed_len` are `uint16`: maximum **65,535 bytes**.
- Attempting to encode a payload whose compressed size exceeds `D` bytes or `65,535` bytes raises `CapacityError`.
