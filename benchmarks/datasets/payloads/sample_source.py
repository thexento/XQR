"""Reed-Solomon encoding and errors-and-erasures decoding over GF(256)."""

from __future__ import annotations

from dataclasses import dataclass

from xqr.constants import RS_MAX_CODEWORD
from xqr.error_correction.gf256 import (
    GF,
    GF_ORDER,
    poly_eval_asc,
    poly_eval_desc,
    poly_mul,
    poly_mul_desc,
)


class ReedSolomonError(ValueError):
    """Raised when a codeword cannot be corrected."""


@dataclass(frozen=True)
class RSDecodeResult:
    data: bytes
    corrected: int
    erasures_used: int


def rs_generator_poly(nsym: int) -> list[int]:
    """Return the generator polynomial, highest-degree coefficient first."""
    if nsym < 0 or nsym > RS_MAX_CODEWORD:
        raise ValueError(f"invalid parity length: {nsym}")
    g = [1]
    for i in range(nsym):
        g = poly_mul_desc(g, [1, GF.exp_of(i)])
    return g


def rs_encode(data: bytes, nsym: int) -> bytes:
    """Systematic RS encoding. Returns `nsym` parity bytes."""
    if nsym < 0 or nsym > RS_MAX_CODEWORD:
        raise ValueError(f"invalid parity length: {nsym}")
    if len(data) + nsym > RS_MAX_CODEWORD:
        raise ValueError(f"codeword too long: {len(data)} + {nsym} > {RS_MAX_CODEWORD}")
    if nsym == 0:
        return b""
    gen = rs_generator_poly(nsym)
    out = list(data) + [0] * nsym
    n_data = len(data)
    mul = GF.mul_table
    for i in range(n_data):
        coef = out[i]
        if coef:
            row = mul[coef]
            for j in range(1, nsym + 1):
                out[i + j] ^= row[gen[j]]
    return bytes(out[n_data:])


def _poly_trim_asc(poly: list[int]) -> list[int]:
    end = len(poly)
    while end > 1 and poly[end - 1] == 0:
        end -= 1
    return poly[:end]


def berlekamp_massey(sequence: list[int]) -> list[int]:
    """Return the shortest LFSR polynomial (ascending, constant term 1)."""
    c = [1]
    b_poly = [1]
    l_deg = 0
    shift = 1
    b = 1
    for n in range(len(sequence)):
        discrepancy = sequence[n]
        for i in range(1, l_deg + 1):
            if i < len(c):
                discrepancy ^= GF.mul(c[i], sequence[n - i])
        if discrepancy == 0:
            shift += 1
            continue
        coef = GF.div(discrepancy, b)
        t = c.copy()
        needed = len(b_poly) + shift
        if len(c) < needed:
            c.extend([0] * (needed - len(c)))
        for j, bv in enumerate(b_poly):
            if bv:
                c[j + shift] ^= GF.mul(coef, bv)
        if 2 * l_deg <= n:
            l_deg = n + 1 - l_deg
            b_poly = t
            b = discrepancy
            shift = 1
        else:
            shift += 1
    return _poly_trim_asc(c[: l_deg + 1])


def _syndromes(codeword: bytes, nsym: int) -> list[int]:
    return [poly_eval_desc(list(codeword), GF.exp_of(i)) for i in range(nsym)]


def rs_decode(
    codeword: bytes,
    nsym: int,
    erasures: list[int] | tuple[int, ...] = (),
) -> RSDecodeResult:
    """Decode an RS codeword, correcting errors and optional erasures.

    `erasures` are byte indices into `codeword` (0 = first transmitted byte).
    """
    if nsym == 0:
        return RSDecodeResult(bytes(codeword), 0, 0)
    n = len(codeword)
    if n < nsym or n > RS_MAX_CODEWORD:
        raise ReedSolomonError(f"invalid codeword length {n} for parity {nsym}")
    unique_erasures = sorted(set(int(p) for p in erasures))
    if any(p < 0 or p >= n for p in unique_erasures):
        raise ReedSolomonError("erasure position outside codeword")
    n_erase = len(unique_erasures)
    if n_erase > nsym:
        raise ReedSolomonError(f"too many erasures: {n_erase} > {nsym}")

    synd = _syndromes(codeword, nsym)
    if not any(synd):
        return RSDecodeResult(bytes(codeword), 0, n_erase)

    # Erasure locator Gamma(x) = prod (1 + X_j x), ascending; X_j = alpha^(n-1-pos).
    gamma = [1]
    for pos in unique_erasures:
        xj = GF.exp_of(n - 1 - pos)
        gamma = poly_mul(gamma, [1, xj])

    # Modified syndromes T = S * Gamma mod x^nsym; ignore the first n_erase terms.
    t_full = poly_mul(synd, gamma)
    t_mod = t_full[:nsym]
    sequence = t_mod[n_erase:nsym]
    error_locator = berlekamp_massey(sequence)
    n_errors = len(error_locator) - 1
    if 2 * n_errors + n_erase > nsym:
        raise ReedSolomonError(
            f"too many errors for parity: 2*{n_errors} + {n_erase} > {nsym}"
        )

    locator = _poly_trim_asc(poly_mul(gamma, error_locator))
    degree = len(locator) - 1
    if degree == 0:
        # Syndromes were non-zero, so a degree-zero locator cannot be valid.
        raise ReedSolomonError("invalid zero-degree error locator")

    # Chien search over all codeword positions.
    error_positions: list[int] = []
    for pos in range(n):
        x_inv = GF.exp_of(-(n - 1 - pos))
        if poly_eval_asc(locator, x_inv) == 0:
            error_positions.append(pos)
    if len(error_positions) != degree:
        raise ReedSolomonError(
            f"locator degree {degree} but found {len(error_positions)} roots"
        )

    # Omega(x) = S(x) * Lambda(x) mod x^nsym; degree < degree(Lambda).
    omega = poly_mul(synd, locator)[:degree]

    # Formal derivative of the locator, ascending coefficients.
    deriv = [locator[i] if i % 2 == 1 else 0 for i in range(1, len(locator))]

    corrected = bytearray(codeword)
    changed = 0
    for pos in error_positions:
        xj = GF.exp_of(n - 1 - pos)
        x_inv = GF.exp_of(-(n - 1 - pos))
        denom = poly_eval_asc(deriv, x_inv)
        if denom == 0:
            raise ReedSolomonError("locator derivative vanished at root")
        omega_val = poly_eval_asc(omega, x_inv)
        magnitude = GF.mul(xj, GF.div(omega_val, denom))
        if magnitude:
            corrected[pos] ^= magnitude
            changed += 1

    if any(_syndromes(bytes(corrected), nsym)):
        raise ReedSolomonError("syndrome check failed after correction")

    return RSDecodeResult(bytes(corrected), changed, n_erase)


def verify_parity(data: bytes, parity: bytes) -> bool:
    """Check that a data/parity pair forms a valid codeword."""
    nsym = len(parity)
    return not any(_syndromes(bytes(data) + bytes(parity), nsym))

"""Reed-Solomon encoding and errors-and-erasures decoding over GF(256)."""

from __future__ import annotations

from dataclasses import dataclass

from xqr.constants import RS_MAX_CODEWORD
from xqr.error_correction.gf256 import (
    GF,
    GF_ORDER,
    poly_eval_asc,
    poly_eval_desc,
    poly_mul,
    poly_mul_desc,
)


class ReedSolomonError(ValueError):
    """Raised when a codeword cannot be corrected."""


@dataclass(frozen=True)
class RSDecodeResult:
    data: bytes
    corrected: int
    erasures_used: int


def rs_generator_poly(nsym: int) -> list[int]:
    """Return the generator polynomial, highest-degree coefficient first."""
    if nsym < 0 or nsym > RS_MAX_CODEWORD:
        raise ValueError(f"invalid parity length: {nsym}")
    g = [1]
    for i in range(nsym):
        g = poly_mul_desc(g, [1, GF.exp_of(i)])
    return g


def rs_encode(data: bytes, nsym: int) -> bytes:
    """Systematic RS encoding. Returns `nsym` parity bytes."""
    if nsym < 0 or nsym > RS_MAX_CODEWORD:
        raise ValueError(f"invalid parity length: {nsym}")
    if len(data) + nsym > RS_MAX_CODEWORD:
        raise ValueError(f"codeword too long: {len(data)} + {nsym} > {RS_MAX_CODEWORD}")
    if nsym == 0:
        return b""
    gen = rs_generator_poly(nsym)
    out = list(data) + [0] * nsym
    n_data = len(data)
    mul = GF.mul_table
    for i in range(n_data):
        coef = out[i]
        if coef:
            row = mul[coef]
            for j in range(1, nsym + 1):
                out[i + j] ^= row[gen[j]]
    return bytes(out[n_data:])


def _poly_trim_asc(poly: list[int]) -> list[int]:
    end = len(poly)
    while end > 1 and poly[end - 1] == 0:
        end -= 1
    return poly[:end]


def berlekamp_massey(sequence: list[int]) -> list[int]:
    """Return the shortest LFSR polynomial (ascending, constant term 1)."""
    c = [1]
    b_poly = [1]
    l_deg = 0
    shift = 1
    b = 1
    for n in range(len(sequence)):
        discrepancy = sequence[n]
        for i in range(1, l_deg + 1