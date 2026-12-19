"""Finite field GF(2^8) arithmetic for Reed-Solomon coding.

Primitive polynomial: x^8 + x^4 + x^3 + x^2 + 1 (0x11D).
Generator element: alpha = 2.
"""

from __future__ import annotations

PRIMITIVE_POLY = 0x11D
GF_SIZE = 256
GF_ORDER = 255


class GF256:
    """Lookup-table GF(256) arithmetic."""

    def __init__(self) -> None:
        exp = [0] * (GF_ORDER * 2)
        log = [0] * GF_SIZE
        x = 1
        for i in range(GF_ORDER):
            exp[i] = x
            log[x] = i
            x <<= 1
            if x & 0x100:
                x ^= PRIMITIVE_POLY
        for i in range(GF_ORDER, GF_ORDER * 2):
            exp[i] = exp[i - GF_ORDER]
        self.exp = exp
        self.log = log
        # Full multiplication table is faster than log/exp lookups in Python.
        mul = [[0] * GF_SIZE for _ in range(GF_SIZE)]
        for a in range(1, GF_SIZE):
            la = log[a]
            row = mul[a]
            for b in range(1, GF_SIZE):
                row[b] = exp[la + log[b]]
        self.mul_table = mul
        self.inv_table = [0] * GF_SIZE
        for a in range(1, GF_SIZE):
            self.inv_table[a] = exp[GF_ORDER - log[a]]

    def mul(self, a: int, b: int) -> int:
        return self.mul_table[a][b]

    def div(self, a: int, b: int) -> int:
        if b == 0:
            raise ZeroDivisionError("division by zero in GF(256)")
        if a == 0:
            return 0
        return self.mul_table[a][self.inv_table[b]]

    def inv(self, a: int) -> int:
        if a == 0:
            raise ZeroDivisionError("zero has no inverse in GF(256)")
        return self.inv_table[a]

    def pow(self, a: int, n: int) -> int:
        if n == 0:
            return 1
        if a == 0:
            return 0
        return self.exp[(self.log[a] * n) % GF_ORDER]

    def exp_of(self, n: int) -> int:
        return self.exp[n % GF_ORDER]


GF = GF256()


def poly_eval_desc(poly: list[int], x: int) -> int:
    """Evaluate a polynomial given highest-degree-first at x using Horner."""
    y = 0
    for coef in poly:
        y = GF.mul(y, x) ^ coef
    return y


def poly_eval_asc(poly: list[int], x: int) -> int:
    """Evaluate a polynomial given lowest-degree-first at x."""
    y = 0
    for coef in reversed(poly):
        y = GF.mul(y, x) ^ coef
    return y


def poly_mul(a: list[int], b: list[int]) -> list[int]:
    """Multiply two polynomials in coefficient order (both same convention)."""
    out = [0] * (len(a) + len(b) - 1)
    for i, av in enumerate(a):
        if av == 0:
            continue
        row = GF.mul_table[av]
        for j, bv in enumerate(b):
            if bv:
                out[i + j] ^= row[bv]
    return out


def poly_mul_desc(a: list[int], b: list[int]) -> list[int]:
    """Multiply two highest-degree-first polynomials."""
    out = [0] * (len(a) + len(b) - 1)
    for i, av in enumerate(a):
        if av == 0:
            continue
        row = GF.mul_table[av]
        for j, bv in enumerate(b):
            if bv:
                out[i + j] ^= row[bv]
    return out


def poly_add(a: list[int], b: list[int]) -> list[int]:
    """Add two GF(2^m) polynomials (XOR) truncating to the shorter length."""
    return [x ^ y for x, y in zip(a, b)]


def poly_scale(a: list[int], s: int) -> list[int]:
    row = GF.mul_table[s]
    return [row[x] for x in a]


def strip_leading_zeros_desc(poly: list[int]) -> list[int]:
    i = 0
    while i < len(poly) - 1 and poly[i] == 0:
        i += 1
    return poly[i:]
