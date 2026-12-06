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


_B1_KINDS = (
    "WMA", "DEMA", "TEMA", "KAMA", "LSMA", "McGinleyDynamic", "VWMA", "Momentum",
    "AwesomeOscillator", "ForceIndex", "PriceVolumeTrend", "AccumulationDistribution",
)  # fmt: skip
_B1_CASES = [
    c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B1_KINDS
]


@pytest.mark.parametrize("case", _B1_CASES, ids=[f"{c['indicator']}-{c['case']}" for c in _B1_CASES])
def test_golden_parity_batch1(case: dict) -> None:
    """Wheel WMA/DEMA/TEMA/KAMA/LSMA/McGinley/VWMA/Momentum/AO/ForceIndex/PVT/A-D replay the golden vectors (root gap 0016)."""
    from tantra.indicators.momentum.awesome_oscillator import AwesomeOscillator
    from tantra.indicators.momentum.momentum_ind import Momentum
    from tantra.indicators.moving_average import (
        Dema,
        Kama,
        Lsma,
        McGinleyDynamic,
        Tema,
        Vwma,
        Wma,
    )
    from tantra.indicators.volume.accumulation_distribution import (
        AccumulationDistribution,
    )
    from tantra.indicators.volume.force_index import ForceIndex
    from tantra.indicators.volume.price_volume_trend import PriceVolumeTrend

    kind, p = case["indicator"], case["params"]
    makers = {
        "WMA": lambda: Wma(p["period"]),
        "DEMA": lambda: Dema(p["period"]),
        "TEMA": lambda: Tema(p["period"]),
        "KAMA": lambda: Kama(p["period"], p["fast"], p["slow"]),
        "LSMA": lambda: Lsma(p["period"], p["offset"]),
        "McGinleyDynamic": lambda: McGinleyDynamic(p["period"], Decimal(p["k"])),
        "VWMA": lambda: Vwma(p["period"]),
        "Momentum": lambda: Momentum(p["period"]),
        "AwesomeOscillator": lambda: AwesomeOscillator(p["fast"], p["slow"]),
        "ForceIndex": lambda: ForceIndex(p["period"]),
        "PriceVolumeTrend": PriceVolumeTrend,
        "AccumulationDistribution": AccumulationDistribution,
    }
    ind = makers[kind]()
    vols = [Decimal(v) for v in case.get("volumes", ["0"] * len(case["values"]))]
    for close, bar, vol, want in zip(case["closes"], case["bars"], vols, case["values"], strict=True):
        h, lo, c = Decimal(bar[1]), Decimal(bar[2]), Decimal(bar[3])
        if kind in ("VWMA", "ForceIndex", "PriceVolumeTrend"):
            got = ind.update(Decimal(close), vol)
        elif kind == "AwesomeOscillator":
            got = ind.update(h, lo)
        elif kind == "AccumulationDistribution":
            got = ind.update(h, lo, c, vol)
        else:
            got = ind.update(Decimal(close))
        if want is None:
            assert got is None
        else:
            assert got is not None
            assert _r(got) == _r(Decimal(want))
