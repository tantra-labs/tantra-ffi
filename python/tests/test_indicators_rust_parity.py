"""Replay the golden indicator fixture through the Rust-delegating wheel classes."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from tantra.indicators import Atr, Bollinger, Ema, Macd, Rsi, Sma, Supertrend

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
