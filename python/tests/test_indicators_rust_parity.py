"""Replay the golden indicator fixture through the Rust-delegating wheel classes."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from tantra.indicators import (
    Atr,
    Bollinger,
    Ema,
    Hma,
    Keltner,
    Macd,
    ParabolicSar,
    Rma,
    Roc,
    Rsi,
    Sma,
    Supertrend,
    UltimateOscillator,
)
from tantra.indicators.trend.adx import Adx
from tantra.indicators.volatility.chandelier_exit import ChandelierExit

_FIXTURE = Path(__file__).parent / "golden" / "indicator_parity.json"
_CASES = [
    c
    for c in json.loads(_FIXTURE.read_text())["cases"]
    if c["indicator"]
    in ("SMA", "RSI", "BollingerBands", "EMA", "MACD", "Supertrend", "ATR")
]


def _r(v: Decimal) -> Decimal:
    return round(v, 20)


@pytest.mark.parametrize("case", _CASES, ids=[c["case"] for c in _CASES])
def test_golden_parity(case: dict) -> None:
    kind, params = case["indicator"], case["params"]
    if kind == "SMA":
        ind = Sma(params["period"])
    elif kind == "RSI":
        ind = Rsi(params["period"])
    elif kind == "EMA":
        ind = Ema(params["period"], "first")
    elif kind == "MACD":
        ind = Macd(params["fast"], params["slow"], params["signal"], seed="first")
    elif kind == "Supertrend":
        ind = Supertrend(params["period"], Decimal(str(params["multiplier"])))
    elif kind == "ATR":
        ind = Atr(params["period"], include_first_bar=True)
    else:
        ind = Bollinger(params["period"], Decimal(str(params["deviations"])))
    if kind in ("Supertrend", "ATR"):
        assert len(case["bars"]) == len(case["values"])
        for bar, want in zip(case["bars"], case["values"], strict=True):
            got = ind.update(Decimal(bar[1]), Decimal(bar[2]), Decimal(bar[3]))
            if want is None:
                assert got is None
            else:
                assert got is not None
                val = got if kind == "ATR" else got.value
                assert _r(val) == _r(Decimal(want))
        return
    assert len(case["closes"]) == len(case["values"])
    for close, want in zip(case["closes"], case["values"], strict=True):
        got = ind.update(Decimal(close))
        if want is None:
            assert got is None
        elif kind in ("BollingerBands", "MACD"):
            assert got is not None
            names = (
                ("upper", "middle", "lower")
                if kind == "BollingerBands"
                else ("macd", "signal", "histogram")
            )
            for name in names:
                assert _r(getattr(got, name)) == _r(Decimal(want[name]))
        else:
            assert got is not None
            assert _r(got) == _r(Decimal(want))


_ROW_CASES = [
    c
    for c in json.loads(_FIXTURE.read_text())["cases"]
    if c["indicator"]
    in ("ROC", "RMA", "HMA", "UltimateOscillator", "ChandelierExit", "Keltner", "ParabolicSar", "ADX")
]


def _flat(v: object) -> object:
    if v is None or isinstance(v, Decimal):
        return v
    if hasattr(v, "__dataclass_fields__"):
        return tuple(getattr(v, f) for f in v.__dataclass_fields__)
    return v


@pytest.mark.parametrize("case", _ROW_CASES, ids=[f"{c['indicator']}-{c['case']}" for c in _ROW_CASES])
def test_golden_parity_delegated(case: dict) -> None:
    """Wheel indicators delegating to Rust replay the golden vectors (root gap 0016)."""
    kind, p = case["indicator"], case["params"]
    makers = {
        "ROC": lambda: Roc(p["period"]),
        "RMA": lambda: Rma(p["period"]),
        "HMA": lambda: Hma(p["period"]),
        "UltimateOscillator": lambda: UltimateOscillator(p["fast"], p["middle"], p["slow"]),
        "ChandelierExit": lambda: ChandelierExit(p["period"], Decimal(p["mult"])),
        "Keltner": lambda: Keltner(p["period"], p["period"], Decimal(p["mult"])),
        "ParabolicSar": lambda: ParabolicSar(
            Decimal(p["start"]), Decimal(p["step"]), Decimal(p["cap"])
        ),
        "ADX": lambda: Adx(p["period"], p["period"]),
    }
    ind = makers[kind]()
    for close, bar, want in zip(case["closes"], case["bars"], case["values"], strict=True):
        h, lo, c = Decimal(bar[1]), Decimal(bar[2]), Decimal(bar[3])
        if kind in ("ROC", "RMA", "HMA"):
            got = ind.update(Decimal(close))
        elif kind == "ParabolicSar":
            got = ind.update(h, lo)
        else:
            got = ind.update(h, lo, c)
        if want is None:
            assert got is None
            continue
        assert got is not None
        if kind == "ChandelierExit":
            assert _r(got.long_stop) == _r(Decimal(want["long_stop"]))
            assert _r(got.short_stop) == _r(Decimal(want["short_stop"]))
        elif kind == "Keltner":
            for name in ("upper", "middle", "lower"):
                assert _r(getattr(got, name)) == _r(Decimal(want[name]))
        elif kind == "ADX":
            assert _r(got.adx) == _r(Decimal(want))
        else:
            assert _r(got) == _r(Decimal(want))


def test_stochastic_flat_window_is_midpoint() -> None:
    from tantra.indicators import Stochastic

    ind = Stochastic(3, 1, 1)
    out = [ind.update(Decimal(10), Decimal(10), Decimal(10)) for _ in range(3)]
    assert out[:2] == [None, None]
    assert out[2].k == Decimal(50)


def test_roc_zero_base_yields_none() -> None:
    ind = Roc(1)
    assert ind.update(Decimal(0)) is None
    assert ind.update(Decimal(5)) is None  # base is 0: no value, as in Rust
    assert ind.update(Decimal(10)) == Decimal(100)
