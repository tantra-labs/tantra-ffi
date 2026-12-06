"""Replay the golden indicator fixture through the Rust-delegating wheel classes."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from tantra.indicators import Bollinger, Rsi, Sma

_FIXTURE = Path(__file__).parent / "golden" / "indicator_parity.json"
_CASES = [
    c
    for c in json.loads(_FIXTURE.read_text())["cases"]
    if c["indicator"] in ("SMA", "RSI", "BollingerBands")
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
    else:
        ind = Bollinger(params["period"], Decimal(str(params["deviations"])))
    assert len(case["closes"]) == len(case["values"])
    for close, want in zip(case["closes"], case["values"], strict=True):
        got = ind.update(Decimal(close))
        if want is None:
            assert got is None
        elif kind == "BollingerBands":
            assert got is not None
            for name in ("upper", "middle", "lower"):
                assert _r(getattr(got, name)) == _r(Decimal(want[name]))
        else:
            assert got is not None
            assert _r(got) == _r(Decimal(want))
