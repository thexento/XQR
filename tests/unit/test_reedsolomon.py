"""Unit tests for Reed-Solomon systematic encoding and errors+erasures decoding."""

from __future__ import annotations

import random

import pytest

from xqr.error_correction.reedsolomon import (
    ReedSolomonError,
    rs_decode,
    rs_encode,
    verify_parity,
)


def test_systematic_encode_and_clean_decode():
    data = b"XQR Reed-Solomon verification payload!"
    parity = rs_encode(data, 16)
    assert len(parity) == 16
    assert verify_parity(data, parity)
    cw = data + parity
    res = rs_decode(cw, 16)
    assert res.data == cw
    assert res.corrected == 0
    assert res.erasures_used == 0


def test_zero_parity_encode_decode():
    data = b"no-ecc"
    assert rs_encode(data, 0) == b""
    res = rs_decode(data, 0)
    assert res.data == data
    assert res.corrected == 0


def test_random_errors_up_to_half_parity():
    rng = random.Random(1234)
    for nsym in (6, 10, 18, 24):
        t = nsym // 2
        for _ in range(25):
            dlen = rng.randint(10, 120)
            data = bytes(rng.randrange(256) for _ in range(dlen))
            cw = bytearray(data + rs_encode(data, nsym))
            n_err = rng.randint(1, t)
            positions = rng.sample(range(len(cw)), n_err)
            for p in positions:
                cw[p] ^= rng.randint(1, 255)
            res = rs_decode(bytes(cw), nsym)
            assert res.data[:dlen] == data
            assert res.corrected == n_err


def test_random_erasures_and_mixed_errors_erasures():
    rng = random.Random(5678)
    nsym = 20
    dlen = 80
    for _ in range(40):
        data = bytes(rng.randrange(256) for _ in range(dlen))
        cw = bytearray(data + rs_encode(data, nsym))
        n_erase = rng.randint(1, nsym - 2)
        n_err = rng.randint(0, (nsym - n_erase) // 2)
        chosen = rng.sample(range(len(cw)), n_erase + n_err)
        erase_pos = chosen[:n_erase]
        err_pos = chosen[n_erase:]
        for p in erase_pos:
            cw[p] ^= rng.randint(1, 255)
        for p in err_pos:
            cw[p] ^= rng.randint(1, 255)
        res = rs_decode(bytes(cw), nsym, erasures=erase_pos)
        assert res.data[:dlen] == data
        assert res.erasures_used == n_erase


def test_too_many_errors_or_erasures_raises():
    rng = random.Random(99)
    data = bytes(rng.randrange(256) for _ in range(60))
    nsym = 12
    cw = bytearray(data + rs_encode(data, nsym))
    # 9 errors exceeds t=6
    for p in rng.sample(range(len(cw)), 9):
        cw[p] ^= rng.randint(1, 255)
    with pytest.raises(ReedSolomonError):
        rs_decode(bytes(cw), nsym)

    # More erasures than parity
    with pytest.raises(ReedSolomonError):
        rs_decode(bytes(data + rs_encode(data, nsym)), nsym, erasures=list(range(nsym + 1)))

    # Out-of-bounds erasure
    with pytest.raises(ReedSolomonError):
        rs_decode(bytes(data + rs_encode(data, nsym)), nsym, erasures=[len(cw)])


def test_codeword_too_long_raises():
    with pytest.raises(ValueError):
        rs_encode(bytes(240), 20)
