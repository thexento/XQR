# References

Only verified real standards, papers, and documentation are listed below.

## Standards & Specifications

1. **ISO/IEC 18004:2024** — *Information technology — Automatic identification and data capture techniques — QR Code bar code symbology specification*. Defines Version 1–40 grids (21×21 to 177×177), finder/alignment/timing geometry, error correction levels L/M/Q/H, masking, and GF(256) Reed–Solomon encoding (`0x11D`).
2. **ISO/IEC 23634:2022** — *Information technology — Automatic identification and data capture techniques — JAB Code polychrome bar code symbology specification*. Benchmarked via Fraunhofer SIT's official reference implementation (`jabcode` v2.0.0, `https://github.com/jabcode/jabcode`).
3. **ITU-T T.81 / ISO/IEC 10918-1 (1992)** — *Information technology — Digital compression and coding of continuous-tone still images (JPEG)*. Defines DCT block quantization and YCbCr chroma subsampling (including 4:2:0) relevant to colour-symbol degradation.
3. **ISO/IEC 11664-4:2019 (CIE S 014-4)** — *Colorimetry — Part 4: CIE 1976 L\*a\*b\* Colour Space*. Perceptually uniform colour space used for palette spacing and nearest-centroid classification.
4. **IEC 61966-2-1:1999** — *Multimedia systems and equipment — Colour measurement and management — Part 2-1: Default RGB colour space — sRGB*. Transfer function and gamut defining the RGB coordinates used in digital rendering.
5. **ISO/IEC 20802 / RFC 1951 (DEFLATE)** — Deutsch, P. (1996). *DEFLATE Compressed Data Format Specification version 1.3*. IETF RFC 1951. Used via Python `zlib` (`level=9`).
6. **RFC 8878 (Zstandard)** — Collet, Y. & Kucherawy, M. (2021). *Zstandard Compression and the 'application/zstd' Media Type*. IETF RFC 8878. Used via `zstandard` (`level=3`).
7. **RFC 7932 (Brotli)** — Alakuijala, J. & Szabadka, Z. (2016). *Brotli Compressed Data Format*. IETF RFC 7932. Used via `brotli` (`quality=6`).
8. **XZ / LZMA2 Container Format** — Collin, L. (2009–2024). *The .xz File Format / LZMA2 compression stream*. Used via Python stdlib `lzma` (`FILTER_LZMA2`, `preset=6`).
9. **CRC-16/CCITT-FALSE** — RevEng CRC Catalogue (`CRC-16/IBM-3740`, poly `0x1021`, init `0xFFFF`, refin/refout `false`, xorout `0x0000`, check `0x29B1`).

## Error Correction & Multi-State 2D Codes

10. Reed, I. S. & Solomon, G. (1960). *Polynomial Codes over Certain Finite Fields*. Journal of the Society for Industrial and Applied Mathematics, 8(2), 300–304.
11. Berlekamp, E. R. (1968). *Algebraic Coding Theory*. McGraw-Hill.
12. Massey, J. L. (1969). *Shift-register synthesis and BCH decoding*. IEEE Transactions on Information Theory, 15(1), 122–127.
13. Forney, G. D. (1965). *On decoding BCH codes*. IEEE Transactions on Information Theory, 11(4), 549–557.
14. Grillo, A., Lentini, A., Querini, M., & Italiano, G. F. (2010). *High Capacity Colored Two Dimensional Codes*. International Multiconference on Computer Science and Information Technology (IMCSIT).
15. Parikh, D. & Jancke, G. (2008). *Localization and Segmentation of A 2D High Capacity Color Barcode*. IEEE Workshop on Applications of Computer Vision (WACV). (Microsoft HCCB.)

## Software Libraries Used in This Repository

16. **segno** (1.6.6) — Pure Python QR Code and Micro QR Code encoder. Used with `boost_error=False` to preserve exact ISO/IEC 18004 V40 baseline capacities.
17. **ZBar / `zbarimg`** (0.23.93) — Open-source barcode reader used to verify traditional QR V40 baseline decodes.
18. **OpenCV (`opencv-python-headless`)** (5.1.0) — Contour hierarchy, template matching, homography warping, image filtering, and sRGB↔CIELAB conversion.
19. **NumPy** (2.5.5), **SciPy** (1.18.1), **Pillow** (13.0.0), **Matplotlib** (3.11.2), **pytest** (9.2.0).
20. **zstandard** (0.26.0) and **brotli** (1.2.1) — Python bindings for Zstandard and Brotli codecs.
