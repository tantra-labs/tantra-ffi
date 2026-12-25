"""One exception base (tantra-ffi gap 0007)."""

import pytest
from tantra import _tantra
from tantra.types import ConversionError, RiskRefused, TantraError
from test_risk import TS, make_order


def test_conversion_error_is_value_error_and_tantra_error() -> None:
    assert issubclass(ConversionError, ValueError)
    assert issubclass(ConversionError, TantraError)
    with pytest.raises(ValueError):
        _tantra.Price("not-a-number")
    with pytest.raises(TantraError):
        _tantra.Price("not-a-number")


def test_risk_refused_is_tantra_error_with_attributes() -> None:
    assert issubclass(RiskRefused, TantraError)
    assert not issubclass(RiskRefused, ValueError)
    engine = _tantra.RiskEngine()
    with pytest.raises(TantraError) as excinfo:
        engine.check_order(make_order(), TS)
    err = excinfo.value
    assert isinstance(err, RiskRefused)
    assert err.rule == "algo_not_registered"
    assert err.code == "forbidden"
    assert isinstance(err.context, dict)
    assert "rule=algo_not_registered" in str(err)


def test_tantra_error_exported_at_top_level() -> None:
    import tantra

    assert tantra.TantraError is TantraError
