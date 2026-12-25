"""Strict decimal input across the FFI boundary (tantra-ffi gap 0011)."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tantra import _tantra
from tantra.types import ConversionError, to_decimal


@pytest.mark.parametrize("bad", [1.5, 0.0, True, False])
def test_float_and_bool_rejected_native(bad: object) -> None:
    with pytest.raises(ConversionError):
        _tantra.Price(bad)


@pytest.mark.parametrize("bad", [1.5, True, float("nan")])
def test_float_and_bool_rejected_python(bad: object) -> None:
    with pytest.raises(ConversionError):
        to_decimal(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity", "inf", "nan"])
def test_nan_inf_rejected(bad: str) -> None:
    with pytest.raises(ConversionError):
        _tantra.Price(bad)
    with pytest.raises(ConversionError):
        to_decimal(bad)
    with pytest.raises(ConversionError):
        to_decimal(Decimal(bad))


def test_decimal_nan_inf_rejected_native() -> None:
    for bad in (Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(ConversionError):
            _tantra.Price(bad)


def test_exponent_forms_accepted() -> None:
    assert _tantra.Price(Decimal("1E+2")).value == Decimal(100)
    assert _tantra.Price("1e-7").value == Decimal("0.0000001")
    assert to_decimal("1e-7") == Decimal("1e-7")


def test_scale_beyond_28_rejected() -> None:
    with pytest.raises(ConversionError):
        _tantra.Price("0." + "0" * 28 + "1")


def test_int_accepted_and_str_unchanged() -> None:
    assert _tantra.Price(5).value == Decimal(5)
    assert to_decimal(5) == Decimal(5)
    assert _tantra.Price("12.50").value == Decimal("12.50")


@given(
    st.decimals(
        min_value=0, max_value=10**9, places=4, allow_nan=False, allow_infinity=False
    )
)
def test_decimal_roundtrip(d: Decimal) -> None:
    assert _tantra.Price(d).value == d
    assert to_decimal(d) == d


_PARITY = [
    "1e-30",
    "1E-28",
    "1e-9223372036854775808",
    "1e9223372036854775807",
    "0." + "0" * 28 + "1",
    "79228162514264337593543950335",
    "79228162514264337593543950336",
    "-79228162514264337593543950336",
    "1e40",
    "1.5e2",
    "12.50",
    "abc",
    "",
]


def _accepts(fn: object, v: object) -> bool:
    try:
        fn(v)  # type: ignore[operator]
    except ConversionError:
        return False
    return True


@pytest.mark.parametrize("text", _PARITY)
def test_parity_str(text: str) -> None:
    assert _accepts(to_decimal, text) == _accepts(_tantra.Price, text)


@pytest.mark.parametrize(
    "text", ["1E-30", "1E-28", "1E+40", "0." + "0" * 30 + "1", "-5"]
)
def test_parity_decimal(text: str) -> None:
    d = Decimal(text)
    py_ok = _accepts(to_decimal, d)
    # Price also rejects negatives; compare on Quantity-free magnitude instead.
    if d < 0:
        assert py_ok
        return
    assert py_ok == _accepts(_tantra.Price, d)


@pytest.mark.parametrize("n", [10**40, 2**96, 2**96 - 1])
def test_parity_int(n: int) -> None:
    assert _accepts(to_decimal, n) == _accepts(_tantra.Price, n)
