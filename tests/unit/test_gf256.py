"""Unit tests for GF(256) arithmetic (primitive polynomial 0x11D)."""

from __future__ import annotations

import random

import pytest

from xqr.error_correction.gf256 import GF, GF_ORDER, poly_eval_asc, poly_eval_desc, poly_mul_desc
from xqr.error_correction.reedsolomon import rs_generator_poly


def test_field_axioms_and_inverse():
    assert GF.mul(0, 123) == 0
    assert GF.mul(1, 123) == 123
    assert GF.exp_of(0) == 1
    assert GF.exp_of(1) == 2
    assert GF.exp_of(GF_ORDER) == 1
    for a in range(1, 256):
        inv = GF.inv(a)
        assert GF.mul(a, inv) == 1
        assert GF.div(a, a) == 1
        assert GF.div(0, a) == 0
    with pytest.raises(ZeroDivisionError):
        GF.inv(0)
    with pytest.raises(ZeroDivisionError):
        GF.div(5, 0)


def test_commutativity_associativity_distributivity():
    rng = random.Random(42)
    for _ in range(200):
        a = rng.randrange(256)
        b = rng.randrange(256)
        c = rng.randrange(256)
        assert GF.mul(a, b) == GF.mul(b, a)
        assert GF.mul(GF.mul(a, b), c) == GF.mul(a, GF.mul(b, c))
        assert GF.mul(a, b ^ c) == (GF.mul(a, b) ^ GF.mul(a, c))


def test_qr_generator_polynomial_nsym_10():
    # Known QR generator log-alpha coefficients for 10 parity codewords (ISO/IEC 18004).
    expected_log_alpha = [0, 251, 67, 46, 61, 118, 70, 64, 94, 32, 45]
    expected = [GF.exp_of(e) for e in expected_log_alpha]
    assert rs_generator_poly(10) == expected


def test_poly_helpers():
    # (x + 1)(x + 2) in GF(256) = x^2 + 3x + 2
    assert poly_mul_desc([1, 1], [1, 2]) == [1, 3, 2]
    assert poly_eval_desc([1, 3, 2], 1) == 0
    assert poly_eval_desc([1, 3, 2], 2) == 0
    assert poly_eval_asc([2, 3, 1], 1) == 0
    assert poly_eval_asc([2, 3, 1], 2) == 0
