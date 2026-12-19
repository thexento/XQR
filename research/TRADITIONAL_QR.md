# Traditional QR Code Research

**Status:** literature/specification review, cross-checked numerically against an independent
encoder implementation (`segno` 1.6.6). No claim in this document is based on a physical
measurement performed for XQR unless explicitly labelled.

## 1. Scope and method

This document establishes the conventional QR Code Model 2 baseline that XQR must beat.
It covers:

- symbol geometry and versions 1–40;
- function patterns and metadata;
- data placement and masking;
- Reed–Solomon error correction;
- encoding modes and segment overhead;
- error-correction levels and capacity;
- the Version 40 deep dive;
- the difference between theoretical, standard, and practically usable capacity;
- physical size and camera-resolution constraints;
- what existing encoders already optimise.

The numerical tables were generated from the block tables in `segno.consts.ECC` and checked
against the widely published capacity table (DENSO WAVE, Thonky, Nayuki). The Version 40
byte capacities in the generated table are exactly 2953 / 2331 / 1663 / 1273 bytes for
L / M / Q / H, which matches the published values.

Primary references are listed in §14. The ISO/IEC 18004 specification is the normative
source; this document paraphrases it and does not reproduce normative text.

---

## 2. QR Code Model 2 architecture

A QR Code Model 2 symbol is a square grid of square modules. Version `V` has:

```
side_modules(V) = 17 + 4V,        V = 1 … 40
side_modules(1)  = 21
side_modules(40) = 177
total_modules(V) = (17 + 4V)^2
total_modules(40) = 31,329
```

The symbol is surrounded by a **quiet zone** of at least 4 modules on every side. The quiet
zone is not part of the symbol matrix but is required for reliable detection. A Version 40
symbol therefore occupies at least `177 + 8 = 185` modules across in the captured/printed
image.

The matrix contains two classes of modules:

1. **Function modules** — finder patterns, separators, timing patterns, alignment patterns,
   format information, version information, and the dark module. Their positions and values
   are fixed by the specification (except format/version bits, which encode metadata).
2. **Data modules** — the remaining modules, which carry the interleaved data and
   error-correction codewords, masked by one of eight mask patterns.

A QR symbol is **not** a simple row-major bitmap. Data placement zig-zags in two-module-wide
columns, and the mask is applied after placement. This matters for any capacity calculation:
the number of data modules is fixed by geometry, but the number of *payload* bytes also
depends on mode headers, character-count indicators, error correction, and padding.

---

## 3. Versions 1–40

| V | Size | Total CW | Data CW L | Data CW M | Data CW Q | Data CW H | Byte L | Byte M | Byte Q | Byte H | Function modules |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 21 | 26 | 19 | 16 | 13 | 9 | 17 | 14 | 11 | 7 | 233 |
| 2 | 25 | 44 | 34 | 28 | 22 | 16 | 32 | 26 | 20 | 14 | 266 |
| 3 | 29 | 70 | 55 | 44 | 34 | 26 | 53 | 42 | 32 | 24 | 274 |
| 4 | 33 | 100 | 80 | 64 | 48 | 36 | 78 | 62 | 46 | 34 | 282 |
| 5 | 37 | 134 | 108 | 86 | 62 | 46 | 106 | 84 | 60 | 44 | 290 |
| 6 | 41 | 172 | 136 | 108 | 76 | 60 | 134 | 106 | 74 | 58 | 298 |
| 7 | 45 | 196 | 156 | 124 | 88 | 66 | 154 | 122 | 86 | 64 | 457 |
| 8 | 49 | 242 | 194 | 154 | 110 | 86 | 192 | 152 | 108 | 84 | 465 |
| 9 | 53 | 292 | 232 | 182 | 132 | 100 | 230 | 180 | 130 | 98 | 473 |
| 10 | 57 | 346 | 274 | 216 | 154 | 122 | 271 | 213 | 151 | 119 | 481 |
| 11 | 61 | 404 | 324 | 254 | 180 | 140 | 321 | 251 | 177 | 137 | 489 |
| 12 | 65 | 466 | 370 | 290 | 206 | 158 | 367 | 287 | 203 | 155 | 497 |
| 13 | 69 | 532 | 428 | 334 | 244 | 180 | 425 | 331 | 241 | 177 | 505 |
| 14 | 73 | 581 | 461 | 365 | 261 | 197 | 458 | 362 | 258 | 194 | 678 |
| 15 | 77 | 655 | 523 | 415 | 295 | 223 | 520 | 412 | 292 | 220 | 686 |
| 16 | 81 | 733 | 589 | 453 | 325 | 253 | 586 | 450 | 322 | 250 | 694 |
| 17 | 85 | 815 | 647 | 507 | 367 | 283 | 644 | 504 | 364 | 280 | 702 |
| 18 | 89 | 901 | 721 | 563 | 397 | 313 | 718 | 560 | 394 | 310 | 710 |
| 19 | 93 | 991 | 795 | 627 | 445 | 341 | 792 | 624 | 442 | 338 | 718 |
| 20 | 97 | 1085 | 861 | 669 | 485 | 385 | 858 | 666 | 482 | 382 | 726 |
| 21 | 101 | 1156 | 932 | 714 | 512 | 406 | 929 | 711 | 509 | 403 | 949 |
| 22 | 105 | 1258 | 1006 | 782 | 568 | 442 | 1003 | 779 | 565 | 439 | 957 |
| 23 | 109 | 1364 | 1094 | 860 | 614 | 464 | 1091 | 857 | 611 | 461 | 965 |
| 24 | 113 | 1474 | 1174 | 914 | 664 | 514 | 1171 | 911 | 661 | 511 | 973 |
| 25 | 117 | 1588 | 1276 | 1000 | 718 | 538 | 1273 | 997 | 715 | 535 | 981 |
| 26 | 121 | 1706 | 1370 | 1062 | 754 | 596 | 1367 | 1059 | 751 | 593 | 989 |
| 27 | 125 | 1828 | 1468 | 1128 | 808 | 628 | 1465 | 1125 | 805 | 625 | 997 |
| 28 | 129 | 1921 | 1531 | 1193 | 871 | 661 | 1528 | 1190 | 868 | 658 | 1270 |
| 29 | 133 | 2051 | 1631 | 1267 | 911 | 701 | 1628 | 1264 | 908 | 698 | 1278 |
| 30 | 137 | 2185 | 1735 | 1373 | 985 | 745 | 1732 | 1370 | 982 | 742 | 1286 |
| 31 | 141 | 2323 | 1843 | 1455 | 1033 | 793 | 1840 | 1452 | 1030 | 790 | 1294 |
| 32 | 145 | 2465 | 1955 | 1541 | 1115 | 845 | 1952 | 1538 | 1112 | 842 | 1302 |
| 33 | 149 | 2611 | 2071 | 1631 | 1171 | 901 | 2068 | 1628 | 1168 | 898 | 1310 |
| 34 | 153 | 2761 | 2191 | 1725 | 1231 | 961 | 2188 | 1722 | 1228 | 958 | 1318 |
| 35 | 157 | 2876 | 2306 | 1812 | 1286 | 986 | 2303 | 1809 | 1283 | 983 | 1641 |
| 36 | 161 | 3034 | 2434 | 1914 | 1354 | 1054 | 2431 | 1911 | 1351 | 1051 | 1649 |
| 37 | 165 | 3196 | 2566 | 1992 | 1426 | 1096 | 2563 | 1989 | 1423 | 1093 | 1657 |
| 38 | 169 | 3362 | 2702 | 2102 | 1502 | 1142 | 2699 | 2099 | 1499 | 1139 | 1665 |
| 39 | 173 | 3532 | 2812 | 2216 | 1582 | 1222 | 2809 | 2213 | 1579 | 1219 | 1673 |
| 40 | 177 | 3706 | 2956 | 2334 | 1666 | 1276 | 2953 | 2331 | 1663 | 1273 | 1681 |

`Total CW` is the number of 8-bit codewords (data + error correction) placed in the symbol.
`Data CW` is the number of data codewords before error-correction parity is added. `Byte`
columns are the maximum bytes in a single byte-mode segment, including the 4-bit mode
indicator and the character-count indicator.

The complete machine-readable table, including numeric/alphanumeric/Kanji capacities and
per-level EC codewords, is in `benchmarks/datasets/qr_capacity_table.json`.

---

## 4. Function patterns

### 4.1 Finder patterns

Three 7 × 7 finder patterns are placed at the top-left, top-right, and bottom-left corners.
Each consists of:

- a 7 × 7 dark border (the outer ring),
- a 5 × 5 light ring,
- a 3 × 3 dark centre.

The 1:1:3:1:1 dark/light run ratio along any row or column through the centre is the
signature used by detectors. A one-module light **separator** surrounds each finder on the
two inner sides, giving an 8 × 8 occupied corner region.

Function-module cost: `3 × 49 = 147` finder modules plus `3 × 15 = 45` separator modules.

### 4.2 Timing patterns

A horizontal timing pattern occupies row 6 from column 8 to the column before the top-right
separator; a vertical timing pattern occupies column 6 from row 8 to the row before the
bottom-left separator. Modules alternate dark/light, starting dark at the finder end.
For Version 40 each timing line has `177 − 16 = 161` modules, for `322` modules total before
accounting for alignment-pattern interruptions.

### 4.3 Alignment patterns

Versions 2–40 contain 5 × 5 alignment patterns: a dark 5 × 5 border, a light 3 × 3 ring, and
a single dark centre. Their centres are chosen from a version-specific coordinate table so
that the patterns are distributed across the symbol. Version 1 has none; Version 40 has 46.

Version 40 alignment-centre coordinates are:

```
6, 30, 58, 86, 114, 142, 170
```

All 7 × 7 = 49 combinations are used except the three finder corners, leaving 46 patterns.
Ten of those patterns lie on the timing row or column and interrupt five timing modules each.
The unique alignment cost is therefore `46 × 25 − 10 × 5 = 1,100` modules when the
timing-pattern overlap is attributed to the alignment patterns.

### 4.4 Format information

Fifteen bits encode:

- 2 bits of error-correction level,
- 3 bits of mask pattern,
- 10 bits of BCH(15,5) error-detection/correction parity.

The generator polynomial is `x^10 + x^8 + x^5 + x^4 + x^2 + x + 1` (0x537); the 15-bit
codeword is XORed with the mask `0x5412`. The 15 bits are written twice, in the strips around
the top-left finder and split between the other two finders. A single fixed dark module
(the "dark module") is always dark; for Version `V` it is at row `4V + 9`, column 8.

Format cost: `2 × 15 + 1 = 31` modules.

### 4.5 Version information

Versions 7–40 carry 18 bits:

- 6 bits of version number,
- 12 bits of BCH(18,6) parity.

Generator: `x^12 + x^11 + x^10 + x^9 + x^8 + x^5 + x^2 + 1` (0x1F25). The 18 bits are
written twice, in 3 × 6 blocks above the bottom-left finder and to the left of the top-right
finder. Versions 1–6 omit this field.

Version cost for V ≥ 7: `2 × 18 = 36` modules.

### 4.6 Version 40 function-module budget

| Component | Modules |
|---|---:|
| Finder patterns (3 × 49) | 147 |
| Separators (3 × 15) | 45 |
| Timing patterns (2 × 161) | 322 |
| Alignment patterns (46 × 25) | 1,150 |
| Format information (2 × 15 + 1 dark module) | 31 |
| Version information (2 × 18) | 36 |
| **Subtotal** | **1,731** |
| Alignment/timing overlap (10 × 5) | −50 |
| **Unique function modules** | **1,681** |
| Data modules (`177² − 1,681`) | **29,648** |
| Data codewords (`29,648 / 8`) | **3,706** |
| Remainder bits | **0** |

This is the cleanest way to see the Version 40 ceiling: **29,648 binary data modules**,
i.e. **3,706 bytes** of codeword space before error correction and before any multi-state
expansion. The published 2,953-byte figure is a *payload* figure after mode overhead and
L-level parity.

---

## 5. Data placement

Data codewords are placed in two-module-wide columns, starting at the bottom-right corner
and moving left. Within each column pair the placement direction alternates upward and
downward. The vertical timing column (column 6) is skipped. Function modules are skipped
wherever they occur.

Bits are placed most-significant-bit first. After all codewords are placed, any remaining
data modules (the "remainder bits") are set to zero. Version 40 has no remainder bits;
versions 2–6 have 7, versions 14–20 have 3, versions 21–27 have 4, and versions 28–34 have 3.

The mask is applied to data modules only, after placement. This ordering is important for
decoders: de-masking must happen before reading codewords, but the mask pattern itself is
derived from the format information.

---

## 6. Masking

Eight mask patterns are defined by predicates on row `i` and column `j` (0-indexed):

| Mask | Predicate |
|---:|---|
| 0 | `(i + j) mod 2 == 0` |
| 1 | `i mod 2 == 0` |
| 2 | `j mod 3 == 0` |
| 3 | `(i + j) mod 3 == 0` |
| 4 | `(floor(i/2) + floor(j/3)) mod 2 == 0` |
| 5 | `(i·j) mod 2 + (i·j) mod 3 == 0` |
| 6 | `((i·j) mod 2 + (i·j) mod 3) mod 2 == 0` |
| 7 | `((i+j) mod 2 + (i·j) mod 3) mod 2 == 0` |

A dark module is inverted when the predicate is true. The encoder evaluates all eight masks
with four penalty rules and selects the lowest score:

- **N1 = 3**: each run of five or more same-colour modules in a row/column scores
  `3 + (run_length − 5)`.
- **N2 = 3**: each 2 × 2 block of identical colour scores 3.
- **N3 = 40**: each occurrence of the 1:1:3:1:1 finder-like pattern with four light modules
  on either side scores 40.
- **N4 = 10**: for dark proportion `d`, score `10 × floor(|100d − 50| / 5)`.

Masking does not change capacity. It changes the spatial statistics of the symbol to make
detection and sampling more reliable, and it is part of why QR codes remain decodable when
printed or photographed.

---

## 7. Reed–Solomon error correction

QR uses Reed–Solomon codes over GF(256) with primitive polynomial

```
x^8 + x^4 + x^3 + x^2 + 1   (0x11D)
```

and generator element α = 2. Data codewords are divided into blocks; each block is encoded
systematically, producing `ec_codewords` parity bytes appended to the block. The blocks are
then interleaved: the first codeword of each block, then the second, and so on, followed by
the parity codewords in the same interleaved order. Interleaving spreads burst damage across
blocks, so a scratch or blur streak does not exhaust one block's correction budget.

A block with `e` parity codewords can correct up to

```
t = floor(e / 2)   codeword errors
```

or, in the errors-and-erasures formulation,

```
2t + s ≤ e
```

where `s` is the number of erased codewords. Erasures are useful when the decoder has
positional confidence information (for example, a module that is visibly ambiguous). QR
decoders commonly use this only indirectly; XQR's decoder uses it explicitly for multi-state
symbols.

The nominal error-correction levels are:

| Level | Approx. recoverable codewords | Typical use |
|---|---:|---|
| L | ~7% | clean digital/print, maximum capacity |
| M | ~15% | general use |
| Q | ~25% | industrial/outdoor |
| H | ~30% | damaged labels, logo overlay |

These percentages are *approximate recovery fractions*, not the fraction of the symbol
devoted to parity. For Version 40 the parity fractions are much larger:

| Level | EC codewords | Total codewords | EC fraction | Correctable codeword fraction (approx.) |
|---|---:|---:|---:|---:|
| L | 750 | 3,706 | 20.2% | 10.1% |
| M | 1,372 | 3,706 | 37.0% | 18.5% |
| Q | 2,040 | 3,706 | 55.0% | 27.5% |
| H | 2,430 | 3,706 | 65.6% | 32.8% |

### 7.1 Version 40 block structure

| Level | Blocks (total, data) | EC per block | Data codewords | EC codewords | Total |
|---|---|---:|---:|---:|---:|
| L | 19 × (148, 118) + 6 × (149, 119) | 30 | 2,956 | 750 | 3,706 |
| M | 18 × (75, 47) + 31 × (76, 48) | 28 | 2,334 | 1,372 | 3,706 |
| Q | 34 × (54, 24) + 34 × (55, 25) | 30 | 1,666 | 2,040 | 3,706 |
| H | 20 × (45, 15) + 61 × (46, 16) | 30 | 1,276 | 2,430 | 3,706 |

The two block sizes per level are required because the data-codeword count is not divisible
by the number of blocks. The decoder must know this exact table; it cannot infer the block
structure from the payload alone.

---

## 8. Encoding modes

QR supports four data modes plus control/extension modes. Each segment begins with a 4-bit
mode indicator and a character-count indicator whose width depends on version and mode.

| Mode | Indicator | Payload encoding | Count-indicator width |
|---|---:|---|---|
| Numeric | 0001 | 3 digits → 10 bits; 2 → 7; 1 → 4 | 10/12/14 bits (V1–9 / V10–26 / V27–40) |
| Alphanumeric | 0010 | 2 chars → 11 bits; 1 → 6 | 9/11/13 bits |
| Byte | 0100 | 8 bits per byte | 8/16 bits |
| Kanji | 1000 | 13 bits per Shift-JIS character | 8/10/12 bits |
| ECI | 0111 | switches character set | variable |
| Structured append | 0011 | splits data across symbols | 16 bits |
| FNC1 (first/second position) | 0101 / 1001 | GS1/AIM application rules | — |

The 45-character alphanumeric alphabet is:

```
0-9 A-Z space $ % * + - . / :
```

Numeric mode is the most efficient for digits (≈3.33 bits/digit); alphanumeric is
≈5.5 bits/character; byte mode is 8 bits/byte; Kanji is 13 bits/character (≈0.54 bytes per
character, because Shift-JIS characters are two bytes in byte mode).

### 8.1 Segment selection

A payload can be split into multiple segments with different modes. The encoder chooses
segment boundaries and modes to minimise total bits:

```
total_bits = Σ_segments (4 + count_bits(mode, version) + payload_bits(segment))
```

This is a shortest-path/dynamic-programming problem. Greedy "use the best mode for the whole
payload" is suboptimal for mixed content such as `"ORDER-1234567890"` (alphanumeric prefix,
numeric suffix). Nayuki's encoder and ZXing both implement segmentation strategies; the QR
specification defines the syntax but does not require a particular segmentation algorithm.
This is one of the few legitimate ways to improve *effective* QR capacity without changing
the symbol geometry.

### 8.2 Padding

After the segments, the encoder appends:

1. a terminator of up to four zero bits (fewer if the remaining capacity is smaller);
2. zero bits to the next byte boundary;
3. alternating pad codewords `0xEC` and `0x11` until the data-codeword capacity is full.

Padding is not payload. A decoder must strip it using the declared segment lengths.

---

## 9. Capacity definitions

The word "capacity" is used for several different quantities. XQR keeps them separate.

### 9.1 Raw module capacity

```
C_raw_bits = D × log2(N)
```

where `D` is the number of data modules and `N` is the number of distinguishable states per
module. For conventional QR, `N = 2`, so `C_raw = D` bits. For Version 40, `D = 29,648`, i.e.
3,706 bytes.

This is an upper bound. It is not achievable payload.

### 9.2 Codeword capacity

For QR, data modules are grouped into 8-bit codewords. The total codeword count is
`floor(D / 8)`, with any remainder bits unused. Version 40 has no remainder bits and
3,706 codewords.

### 9.3 Data-codeword capacity

After reserving error-correction parity for the chosen level:

```
data_codewords = total_codewords − ec_codewords
```

For Version 40-L this is 2,956 bytes. This is still not payload: mode and count indicators
consume bits.

### 9.4 Standard payload capacity

For a single byte-mode segment:

```
payload_bytes = floor((8 × data_codewords − 4 − count_bits) / 8)
```

For Version 40-L: `(8 × 2956 − 4 − 16) / 8 = 2953` bytes.

For numeric/alphanumeric/Kanji the analogous formulas use the mode's bits-per-character
and count-indicator width. The published maximum capacities are:

| Version 40 level | Numeric | Alphanumeric | Byte | Kanji |
|---|---:|---:|---:|---:|
| L | 7,089 | 4,296 | 2,953 | 1,817 |
| M | 5,596 | 3,391 | 2,331 | 1,435 |
| Q | 3,993 | 2,420 | 1,663 | 1,024 |
| H | 3,057 | 1,852 | 1,273 | 784 |

### 9.5 Compressed payload capacity

A QR symbol can store *compressed* bytes. If a 20 KB text file compresses to 2,900 bytes, it
fits in a Version 40-L symbol. It is therefore possible to claim "20 KB in a QR code", but the
claim depends entirely on the data's compressibility. The symbol still stores 2,953 bytes.
For incompressible random data, the ceiling remains 2,953 bytes at L.

This distinction is central to XQR's Experiment A. Compression can raise the *effective
original payload* for compressible datasets, but it cannot raise the *container* capacity.
XQR reports both numbers and always includes random binary data so that compression cannot
inflate the headline result.

### 9.6 Physical capacity

Physical capacity is not measured in bytes. It is the product of:

- module count (fixed by version),
- module pitch (mm/module),
- print/capture resolution (pixels/module),
- optical quality (blur, contrast, distortion),
- error-correction headroom.

A 177 × 177 symbol printed at 60 mm × 60 mm has a module pitch of
`60 / 177 = 0.339 mm`. At 300 DPI that is `0.339 × 300 / 25.4 = 4.0` printed pixels per
module. A 1920 × 1080 camera capturing the symbol across 1,000 pixels gives
`1,000 / 177 = 5.65` camera pixels per module. Both are workable for binary QR; they are
marginal for multi-state classification because each module's *state* must be estimated, not
just its centre colour.

---

## 10. Version 40 deep dive

Version 40 is the largest standard QR symbol:

- 177 × 177 modules = 31,329 modules.
- 1,681 function modules; 29,648 data modules.
- 3,706 codewords; 0 remainder bits.
- 46 alignment patterns.
- Version information present (V ≥ 7).
- Maximum byte payload: 2,953 B (L), 2,331 B (M), 1,663 B (Q), 1,273 B (H).
- Maximum numeric payload: 7,089 digits (L).
- Maximum alphanumeric payload: 4,296 characters (L).
- Maximum Kanji payload: 1,817 characters (L).

### 10.1 Why 2,953 bytes is not the whole story

The 2,953-byte figure is for **one byte-mode segment** with a 16-bit count indicator. If the
payload is pure digits, numeric mode stores 7,089 digits in the same symbol. If it is
alphanumeric, 4,296 characters. If it is Japanese text, 1,817 Kanji characters. The "best"
QR payload therefore depends on the data alphabet. A fair comparison between QR and XQR must
use the same payload bytes and the same error-correction target.

### 10.2 Why not simply use a larger version?

Versions above 40 do not exist in QR Model 2. Micro QR is smaller, not larger. Structured
append can split data across multiple symbols, but the XQR requirement explicitly forbids
multiple images and sequential scanning. A single Version 40 symbol is therefore the correct
fixed-size baseline.

### 10.3 Why not simply increase module count?

Increasing the module count within the same physical size reduces module pitch. At 60 mm
across, 177 modules already give 0.339 mm/module. Doubling to 354 modules would give
0.169 mm/module, which is below reliable inkjet/laser printing and below the sampling limit
of a typical smartphone camera at normal reading distance. XQR keeps 177 × 177 and increases
the *alphabet* per module instead.

---

## 11. What existing QR implementations already optimise

| Implementation | Segmentation | Mask selection | EC optimisation | Notes |
|---|---|---|---|---|
| ZXing (`core`) | Mode selection per segment, some greedy optimisation | Yes, all 8 masks | Fixed level chosen by caller | Widely deployed; Java |
| Nayuki `qrcodegen` | Optimal-ish segment switching (dynamic programming in some ports) | Yes, penalty rules | Fixed level | Clean reference implementation; C/Java/Python/TS |
| `segno` | Automatic mode/version selection; `boost_error` can raise EC level | Yes | Can boost EC level if it fits | Python; used as XQR's QR baseline |
| `qrcode` (Python) | Basic mode selection | Yes | Fixed level | Simpler, less optimal |
| DENSO WAVE reference | Specification-compliant | Yes | Fixed level | Vendor documentation |

Two practical points:

1. **Mask selection is already solved** by standards-compliant encoders. XQR should not
   expect gains there.
2. **Segmentation is not globally standardised.** Different encoders can produce different
   bit counts for the same payload. For a fair baseline, XQR uses a single byte-mode segment
   for binary data and reports both byte-mode and mode-optimised capacities for text.

`segno`'s `boost_error` option is a subtle trap for benchmarking: it silently raises the
error-correction level when the payload fits at a higher level, which changes the symbol's
robustness and capacity. XQR's baseline always sets `boost_error=False` and records the
actual level.

---

## 12. Physical size and camera-resolution analysis

### 12.1 Print size

Let `p` be the module pitch in mm, `s` the symbol side in modules (177), and `q = 4` the
quiet-zone width in modules. The printed side is:

```
L_print = (s + 2q) × p = 185p
```

Examples:

| Module pitch | Printed side (incl. quiet zone) | Modules per mm | Typical process |
|---:|---:|---:|---|
| 0.20 mm | 37.0 mm | 5.0 | high-end laser / commercial print |
| 0.25 mm | 46.3 mm | 4.0 | good laser |
| 0.339 mm | 62.7 mm | 2.95 | 300 DPI, 4 px/module |
| 0.50 mm | 92.5 mm | 2.0 | coarse inkjet |
| 0.677 mm | 125.2 mm | 1.48 | 300 DPI, 8 px/module |

The 0.339 mm row corresponds to a 60 mm symbol body (177 × 0.339 = 60.0 mm) plus quiet zone.
At 300 DPI, one module is 4 printed pixels; at 600 DPI it is 8 printed pixels.

### 12.2 Camera sampling

For a camera image with the symbol spanning `W_sym` pixels:

```
pixels_per_module = W_sym / 177
```

Binary QR decoding typically needs at least 3–4 pixels/module for robust sampling, with more
headroom under blur/perspective. Multi-state classification needs more: each module's
intensity/colour must be estimated to within the decision boundaries between states, not
just thresholded. A reasonable working target is 6–10 pixels/module for 4–8 states, which
means the symbol should span roughly 1,060–1,770 pixels. That fits a 1920 × 1080 smartphone
frame if the code fills a large part of the frame, but not a casual wide shot.

### 12.3 Blur and MTF

Optical blur acts as a low-pass filter. If the module pitch in image pixels is `p_px` and the
blur spot standard deviation is `σ`, the modulation transfer at the module Nyquist frequency
degrades roughly as `exp(−2π²σ²f²)`. A rule of thumb is that `σ` should stay below about
`0.3–0.5` module pitches for reliable multi-level classification. At 6 px/module, that is
`σ ≤ 1.8–3.0 px`. This is one reason XQR's simulated degradation sweep includes Gaussian
blur in the 0.5–3.0 px range.

### 12.4 JPEG and colour

JPEG chroma subsampling (4:2:0) averages colour over 2 × 2 pixel blocks. At 6 px/module this
is a 3 × 3 module neighbourhood; at 4 px/module it is 2 × 2 modules. Colour-state decoders
must either use larger modules or accept chroma bleeding. Luminance-only grayscale states are
less affected because JPEG retains full luma resolution. This is a measurable trade-off
between colour capacity and robustness.

---

## 13. Implications for XQR

1. **The geometry is fixed.** XQR uses 177 × 177 modules to match the Version 40 physical
   reference.
2. **Function overhead is real but manageable.** QR spends 1,681 modules (5.4%) on function
   patterns. XQR can use a lighter custom layout (three finders, timing, sparse alignment,
   calibration, header) and still spend only ~3.5% on structure.
3. **Binary XQR cannot beat QR by much.** With 2 states and a similar error-correction
   budget, XQR's advantage is only the lighter function overhead and possibly better
   compression framing. It is a baseline, not the goal.
4. **The capacity jump comes from `log2(N)`.** Four states double raw capacity; eight states
   triple it. The engineering problem is classification reliability, not arithmetic.
5. **Eight kilobytes requires at least six states.** With four states, the raw ceiling is
   ~7.56 KB even with zero error correction, so 8 KB is mathematically impossible. With six
   states, 8 KB is possible only if total overhead (header + ECC + framing) is below ~15%.
   With eight states, the budget is ~29%.
6. **Compression is orthogonal.** It raises the effective original payload for compressible
   data, but it cannot make random data exceed the container limit. XQR benchmarks both.
7. **Physical testing is essential.** A digital round-trip proves the encoder/decoder logic,
   not camera feasibility. XQR labels simulated results separately and does not claim
   smartphone compatibility without measurements.

---

## 14. References

1. ISO/IEC 18004:2015, *Information technology — Automatic identification and data capture
   techniques — QR Code bar code symbology specification*. Normative source for geometry,
   modes, masking, and Reed–Solomon block tables.
2. DENSO WAVE, *QR Code Essentials* and *QR Code Features*.
   https://www.denso-wave.com/en/adcd/fundamental/qrcode/index.html
3. DENSO WAVE, *QR Code Maximum Data Capacity*.
   https://www.denso-wave.com/en/adcd/fundamental/qrcode/capacity.html
4. Thonky, *QR Code Tutorial* (capacity tables, block structure, mask penalties).
   https://www.thonky.com/qr-code-tutorial/
5. Nayuki, *QR Code generator library* (reference implementation and explanation).
   https://www.nayuki.io/page/qr-code-generator-library
6. ZXing project, *QR Code encoder/decoder*.
   https://github.com/zxing/zxing
7. `segno` Python QR encoder (block tables used for cross-checking).
   https://github.com/heuer/segno
8. ISO/IEC 15415, *2D barcode print quality test specification* (print-quality metrics).
9. ITU-T T.81 / ISO/IEC 10918-1, JPEG standard (chroma subsampling and compression).
10. IEC 61966-2-1:1999, sRGB colour space.
11. CIE 15:2004, *Colorimetry* (CIELAB).
12. RFC 1951 (DEFLATE), RFC 7932 (Brotli), RFC 8878 (Zstandard), and the xz/LZMA2 format
    specification, used in Experiment A.

## 15. Reproduction

The Version 40 table and block structure can be regenerated with:

```bash
.venv/bin/python scripts/qr_capacity_table.py
```

The script reads `segno.consts.ECC`, computes total/data codewords and mode capacities, and
writes `benchmarks/datasets/qr_capacity_table.json`. It does not depend on network access.
