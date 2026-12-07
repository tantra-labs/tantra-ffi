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


_B2_KINDS = (
    "BollingerBandwidth", "BollingerPercentB", "Envelope", "EnvelopeEma", "StandardDeviation",
    "ZScore", "Covariance", "Beta", "ChaikinOscillator", "VolumeOscillator", "EaseOfMovement",
    "ChaikinVolatility",
)  # fmt: skip
_B2_CASES = [
    c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B2_KINDS
]


@pytest.mark.parametrize("case", _B2_CASES, ids=[f"{c['indicator']}-{c['case']}" for c in _B2_CASES])
def test_golden_parity_batch2(case: dict) -> None:
    """Wheel Bollinger bandwidth/%B, Envelope, StdDev, ZScore, Covariance, Beta, Chaikin, VolOsc, EoM replay the golden vectors (root gap 0016)."""
    from tantra.indicators.statistical.beta import Beta
    from tantra.indicators.statistical.covariance import Covariance
    from tantra.indicators.statistical.zscore import ZScore
    from tantra.indicators.volatility.bollinger_bandwidth import BollingerBandwidth
    from tantra.indicators.volatility.bollinger_percent_b import BollingerPercentB
    from tantra.indicators.volatility.chaikin_volatility import ChaikinVolatility
    from tantra.indicators.volatility.envelope import Envelope
    from tantra.indicators.volatility.standard_deviation import StandardDeviation
    from tantra.indicators.volume.chaikin_oscillator import ChaikinOscillator
    from tantra.indicators.volume.ease_of_movement import EaseOfMovement
    from tantra.indicators.volume.volume_oscillator import VolumeOscillator

    kind, p = case["indicator"], case["params"]
    makers = {
        "BollingerBandwidth": lambda: BollingerBandwidth(p["period"], Decimal(p["mult"])),
        "BollingerPercentB": lambda: BollingerPercentB(p["period"], Decimal(p["mult"])),
        "Envelope": lambda: Envelope(p["length"], Decimal(p["percent"]), p["ma_type"]),
        "EnvelopeEma": lambda: Envelope(p["length"], Decimal(p["percent"]), p["ma_type"]),
        "StandardDeviation": lambda: StandardDeviation(p["length"]),
        "ZScore": lambda: ZScore(p["length"]),
        "Covariance": lambda: Covariance(p["length"]),
        "Beta": lambda: Beta(p["length"]),
        "ChaikinOscillator": lambda: ChaikinOscillator(p["fast"], p["slow"]),
        "VolumeOscillator": lambda: VolumeOscillator(p["short"], p["long"]),
        "EaseOfMovement": lambda: EaseOfMovement(p["period"], Decimal(p["divisor"])),
        "ChaikinVolatility": lambda: ChaikinVolatility(p["length"], p["roc_length"]),
    }
    ind = makers[kind]()
    n = len(case["values"])
    vols = [Decimal(v) for v in case.get("volumes", ["0"] * n)]
    bench = [Decimal(b) for b in case.get("benchmarks", ["0"] * n)]
    for close, bar, vol, bm, want in zip(
        case["closes"], case["bars"], vols, bench, case["values"], strict=True
    ):
        h, lo, c = Decimal(bar[1]), Decimal(bar[2]), Decimal(bar[3])
        if kind in ("Covariance", "Beta"):
            got = ind.update(Decimal(close), bm)
        elif kind in ("ChaikinOscillator",):
            got = ind.update(h, lo, c, vol)
        elif kind == "EaseOfMovement":
            got = ind.update(h, lo, c, vol)
        elif kind == "VolumeOscillator":
            got = ind.update(vol)
        elif kind == "ChaikinVolatility":
            got = ind.update(h, lo)
        else:
            got = ind.update(Decimal(close))
        if want is None:
            assert got is None
        elif isinstance(want, dict):
            assert got is not None
            for name in ("upper", "middle", "lower"):
                assert _r(getattr(got, name)) == _r(Decimal(want[name]))
        else:
            assert got is not None
            assert _r(got) == _r(Decimal(want))


_B3_KINDS = (
    "StochRsi", "ConnorsRsi", "Tsi", "Kdj", "KdjMixed", "CoppockCurve", "RelativeVigorIndex",
    "ChandeKrollStop", "AdvanceDeclineLine", "McClellanOscillator", "Trin", "UpDownVolumeRatio",
    "PutCallRatio",
)  # fmt: skip
_B3_CASES = [
    c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B3_KINDS
]
_B3_DICT_KEYS = {
    "StochRsi": ("k", "d"),
    "Tsi": ("tsi", "signal"),
    "Kdj": ("k", "d", "j"),
    "KdjMixed": ("k", "d", "j"),
    "RelativeVigorIndex": ("rvgi", "signal"),
    "ChandeKrollStop": ("long_stop", "short_stop"),
}


@pytest.mark.parametrize("case", _B3_CASES, ids=[f"{c['indicator']}-{c['case']}" for c in _B3_CASES])
def test_golden_parity_batch3(case: dict) -> None:
    """Wheel StochRsi/ConnorsRsi/Tsi/Kdj/Coppock/RVGI/ChandeKroll and breadth indicators replay the golden vectors (root gap 0016)."""
    from tantra.indicators.breadth import (
        AdvanceDeclineLine,
        McClellanOscillator,
        PutCallRatio,
        Trin,
        UpDownVolumeRatio,
    )
    from tantra.indicators.momentum.connors_rsi import ConnorsRsi
    from tantra.indicators.momentum.coppock_curve import CoppockCurve
    from tantra.indicators.momentum.kdj import Kdj
    from tantra.indicators.momentum.relative_vigor_index import RelativeVigorIndex
    from tantra.indicators.momentum.stoch_rsi import StochRsi
    from tantra.indicators.momentum.tsi import Tsi
    from tantra.indicators.trend.chande_kroll_stop import ChandeKrollStop

    kind, p = case["indicator"], case["params"]
    makers = {
        "StochRsi": lambda: StochRsi(
            p["rsi_length"], p["stoch_length"], p["k_smooth"], p["d_smooth"]
        ),
        "ConnorsRsi": lambda: ConnorsRsi(p["rsi_length"], p["streak_length"], p["rank_length"]),
        "Tsi": lambda: Tsi(p["long"], p["short"], p["signal"]),
        "Kdj": lambda: Kdj(p["fastk"], p["slowk"], p["slowd"], p["slowk_ma"], p["slowd_ma"]),
        "KdjMixed": lambda: Kdj(p["fastk"], p["slowk"], p["slowd"], p["slowk_ma"], p["slowd_ma"]),
        "CoppockCurve": lambda: CoppockCurve(p["wma_length"], p["long_roc"], p["short_roc"]),
        "RelativeVigorIndex": lambda: RelativeVigorIndex(p["length"]),
        "ChandeKrollStop": lambda: ChandeKrollStop(p["p"], Decimal(p["x"]), p["q"]),
        "AdvanceDeclineLine": lambda: AdvanceDeclineLine(),
        "McClellanOscillator": lambda: McClellanOscillator(p["fast"], p["slow"]),
        "Trin": lambda: Trin(),
        "UpDownVolumeRatio": lambda: UpDownVolumeRatio(),
        "PutCallRatio": lambda: PutCallRatio(p["smoothing"]),
    }
    breadth_keys = {
        "AdvanceDeclineLine": ("advances", "declines"),
        "McClellanOscillator": ("advances", "declines"),
        "Trin": ("advances", "declines", "adv_volume", "dec_volume"),
        "UpDownVolumeRatio": ("adv_volume", "dec_volume"),
        "PutCallRatio": ("put_volume", "call_volume"),
    }
    ind = makers[kind]()
    for i, (close, bar, want) in enumerate(
        zip(case["closes"], case["bars"], case["values"], strict=True)
    ):
        o, h, lo, c = (Decimal(x) for x in bar)
        if kind in breadth_keys:
            got = ind.update(*(Decimal(case["inputs"][k][i]) for k in breadth_keys[kind]))
        elif kind in ("Kdj", "KdjMixed", "ChandeKrollStop"):
            got = ind.update(h, lo, c)
        elif kind == "RelativeVigorIndex":
            got = ind.update(o, h, lo, c)
        else:
            got = ind.update(Decimal(close))
        if want is None:
            assert got is None
        elif isinstance(want, dict):
            assert got is not None
            vals = got if isinstance(got, tuple) else tuple(getattr(got, k) for k in _B3_DICT_KEYS[kind])
            for v, k in zip(vals, _B3_DICT_KEYS[kind], strict=True):
                assert _r(v) == _r(Decimal(want[k]))
        else:
            assert got is not None
            assert _r(got) == _r(Decimal(want))


_B4_KINDS = (
    "Alma", "HurstExponent", "HistoricalVolatility", "ChoppinessIndex", "Correlation",
    "WilliamsFractals", "FibonacciRetracement", "LinearRegression", "KlingerOscillator",
    "VolatilityStop",
)  # fmt: skip
_B4_CASES = [
    c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B4_KINDS
]
# Transcendental (exp/ln/log10) kinds are compared within the declared tolerance (generator
# `_B4_TOL`); everything else is exact to 20 dp.
_B4_TOL_KINDS = ("Alma", "HurstExponent", "HistoricalVolatility", "ChoppinessIndex")
_B4_TOL = Decimal("1e-12")
_B4_FIELDS = {
    "WilliamsFractals": ("up", "down"),
    "FibonacciRetracement": ("l0", "l236", "l382", "l500", "l618", "l786", "l1000"),
    "LinearRegression": ("value", "slope", "upper", "lower"),
    "KlingerOscillator": ("klinger", "signal"),
    "VolatilityStop": ("value", "direction"),
}


def _b4_close(kind: str, got: Decimal, want: Decimal) -> bool:
    if kind in _B4_TOL_KINDS:
        return abs(got - want) <= _B4_TOL
    return _r(got) == _r(want)


@pytest.mark.parametrize("case", _B4_CASES, ids=[f"{c['indicator']}-{c['case']}" for c in _B4_CASES])
def test_golden_parity_batch4(case: dict) -> None:
    """Wheel Alma/Hurst/HistoricalVolatility/Choppiness/Correlation/Fractals/Fibonacci/LinReg/Klinger/VolatilityStop replay the golden vectors (root gap 0016)."""
    from tantra.indicators.moving_average.alma import Alma
    from tantra.indicators.statistical.correlation import Correlation
    from tantra.indicators.statistical.hurst_exponent import HurstExponent
    from tantra.indicators.support_resistance.fibonacci_retracement import (
        FibonacciRetracement,
    )
    from tantra.indicators.support_resistance.williams_fractals import WilliamsFractals
    from tantra.indicators.trend.linear_regression import LinearRegression
    from tantra.indicators.volatility.choppiness_index import ChoppinessIndex
    from tantra.indicators.volatility.historical_volatility import HistoricalVolatility
    from tantra.indicators.volatility.volatility_stop import VolatilityStop
    from tantra.indicators.volume.klinger_oscillator import KlingerOscillator

    kind, p = case["indicator"], case["params"]
    makers = {
        "Alma": lambda: Alma(p["period"], Decimal(p["offset"]), Decimal(p["sigma"])),
        "HurstExponent": lambda: HurstExponent(p["length"]),
        "HistoricalVolatility": lambda: HistoricalVolatility(
            p["length"], Decimal(p["periods_per_year"])
        ),
        "ChoppinessIndex": lambda: ChoppinessIndex(p["length"]),
        "Correlation": lambda: Correlation(p["length"]),
        "WilliamsFractals": lambda: WilliamsFractals(),
        "FibonacciRetracement": lambda: FibonacciRetracement(p["length"]),
        "LinearRegression": lambda: LinearRegression(
            p["length"], Decimal(p["upper_deviation"]), Decimal(p["lower_deviation"])
        ),
        "KlingerOscillator": lambda: KlingerOscillator(p["fast"], p["slow"], p["signal"]),
        "VolatilityStop": lambda: VolatilityStop(p["length"], Decimal(p["mult"])),
    }
    ind = makers[kind]()
    vols = case.get("volumes")
    bench = case.get("benchmarks")
    for i, (close, bar, want) in enumerate(
        zip(case["closes"], case["bars"], case["values"], strict=True)
    ):
        _, h, lo, c = (Decimal(x) for x in bar)
        if kind in ("ChoppinessIndex", "VolatilityStop"):
            got = ind.update(h, lo, c)
        elif kind in ("WilliamsFractals", "FibonacciRetracement"):
            got = ind.update(h, lo)
        elif kind == "KlingerOscillator":
            assert vols is not None
            got = ind.update(h, lo, c, Decimal(vols[i]))
        elif kind == "Correlation":
            assert bench is not None
            got = ind.update(Decimal(close), Decimal(bench[i]))
        else:
            got = ind.update(Decimal(close))
        if want is None:
            assert got is None
            continue
        assert got is not None
        if kind in _B4_FIELDS:
            for name in _B4_FIELDS[kind]:
                assert _b4_close(kind, getattr(got, name), Decimal(want[name])), (kind, i, name)
        else:
            assert _b4_close(kind, got, Decimal(want)), (kind, i, got, want)


_B5_CASES = [c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] == "MFI"]


@pytest.mark.parametrize("case", _B5_CASES, ids=[c["case"] for c in _B5_CASES])
def test_golden_parity_batch5(case: dict) -> None:
    """Wheel MoneyFlowIndex (standard typical-price MFI, Rust-delegated) replays the golden vectors (root gap 0016)."""
    from tantra.indicators.volume.money_flow_index import MoneyFlowIndex

    ind = MoneyFlowIndex(case["params"]["period"])
    for bar, vol, want in zip(case["bars"], case["volumes"], case["values"], strict=True):
        got = ind.update(Decimal(bar[1]), Decimal(bar[2]), Decimal(bar[3]), Decimal(vol))
        if want is None:
            assert got is None
        else:
            assert got is not None
            assert _r(got) == _r(Decimal(want))


_B6A_KINDS = ("KST", "FisherTransform", "VWAP")
_B6A_CASES = [c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B6A_KINDS]


@pytest.mark.parametrize(
    "case", _B6A_CASES, ids=[f"{c['indicator']}-{c['case']}" for c in _B6A_CASES]
)
def test_golden_parity_batch6a(case: dict) -> None:
    """Wheel Kst/FisherTransform/Vwap (Rust-delegated) replay the golden vectors (root gap 0016)."""
    from tantra.indicators.momentum.fisher_transform import FisherTransform
    from tantra.indicators.momentum.kst import Kst
    from tantra.indicators.volume.vwap import Vwap

    kind = case["indicator"]
    params = case["params"]
    tol = Decimal("1e-12")
    if kind == "KST":
        ind = Kst(*params["roc"], *params["sma"], params["signal"])
    elif kind == "FisherTransform":
        ind = FisherTransform(params["length"])
    else:
        ind = Vwap(Decimal(params["band_mult"]))
    vols = case.get("volumes")
    tss = case.get("timestamps")
    for i, (close, bar, want) in enumerate(
        zip(case["closes"], case["bars"], case["values"], strict=True)
    ):
        _, h, lo, c = (Decimal(x) for x in bar)
        if kind == "KST":
            got = ind.update(Decimal(close))
        elif kind == "FisherTransform":
            got = ind.update(h, lo)
        else:
            assert vols is not None and tss is not None
            got = ind.update(h, lo, c, Decimal(vols[i]), tss[i])
        if want is None:
            assert got is None
            continue
        assert got is not None
        for name, w in want.items():
            g = getattr(got, name)
            if kind == "KST":
                assert _r(g) == _r(Decimal(w)), (i, name)
            else:
                assert abs(g - Decimal(w)) <= tol, (kind, i, name, g, w)


_B7_KINDS = ("Ichimoku", "PivotPoints")
_B7_CASES = [
    c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B7_KINDS
]


@pytest.mark.parametrize(
    "case",
    _B7_CASES,
    ids=[
        f"{c['indicator']}-{c['case']}-{sorted(c['params'].values())}"
        for c in _B7_CASES
    ],
)
def test_golden_parity_batch7(case: dict) -> None:
    """Wheel Ichimoku/PivotPoints (Rust-delegated) replay the golden vectors exactly (root gap 0016)."""
    from tantra.indicators.support_resistance.pivot_points import PivotPoints
    from tantra.indicators.trend.ichimoku import Ichimoku

    kind = case["indicator"]
    params = case["params"]
    ind = Ichimoku(**params) if kind == "Ichimoku" else PivotPoints(params["mode"])
    tss = case.get("timestamps")
    for i, (bar, want) in enumerate(zip(case["bars"], case["values"], strict=True)):
        _, h, lo, c = (Decimal(x) for x in bar)
        if kind == "Ichimoku":
            got = ind.update(h, lo)
            if want is None:
                assert got is None, i
                continue
            assert got is not None
            for name, g in zip(("span_a", "span_b"), got, strict=True):
                assert _r(g) == _r(Decimal(want[name])), (i, name)
        else:
            assert tss is not None
            pv = ind.update(h, lo, c, tss[i])
            if want is None:
                assert pv is None, i
                continue
            assert pv is not None
            for name, w in want.items():
                assert _r(getattr(pv, name)) == _r(Decimal(w)), (i, name)


_B8_KINDS = ("Trix", "MassIndex", "ElderRay", "Cpr")
_B8_CASES = [
    c for c in json.loads(_FIXTURE.read_text())["cases"] if c["indicator"] in _B8_KINDS
]


@pytest.mark.parametrize(
    "case",
    _B8_CASES,
    ids=[
        f"{c['indicator']}-{c['case']}-{sorted(c['params'].values())}"
        for c in _B8_CASES
    ],
)
def test_golden_parity_batch8(case: dict) -> None:
    """Wheel Trix/MassIndex/ElderRay/Cpr (Rust-delegated) replay the golden vectors (root gap 0016)."""
    from tantra.indicators.momentum.elder_ray import ElderRay
    from tantra.indicators.momentum.trix import Trix
    from tantra.indicators.support_resistance.cpr import Cpr
    from tantra.indicators.volatility.mass_index import MassIndex

    kind = case["indicator"]
    params = case["params"]
    tol = Decimal("1e-12")
    ind = {
        "Trix": lambda: Trix(params.get("period", 15)),
        "MassIndex": lambda: MassIndex(params.get("period", 25)),
        "ElderRay": lambda: ElderRay(params.get("period", 13)),
        "Cpr": lambda: Cpr(),
    }[kind]()
    for i, (close, bar, want) in enumerate(
        zip(case["closes"], case["bars"], case["values"], strict=True)
    ):
        _, h, lo, c = (Decimal(x) for x in bar)
        if kind == "Trix":
            got = ind.update(Decimal(close))
        elif kind == "MassIndex":
            got = ind.update(h, lo)
        else:
            got = ind.update(h, lo, c)
        if want is None:
            assert got is None, (kind, i)
            continue
        assert got is not None, (kind, i)
        if isinstance(want, str):
            assert abs(got - Decimal(want)) <= tol, (kind, i, got, want)
        else:
            for name, w in want.items():
                assert abs(getattr(got, name) - Decimal(w)) <= tol, (kind, i, name)


def test_keltner_chandelier_delegate_and_distinct_lengths() -> None:
    """Keltner/ChandelierExit are Rust-delegated (golden replay in test_golden_parity_delegated, root gap 0016 batch 9)."""
    from tantra import _tantra
    from tantra.indicators.moving_average.averages import Ema
    from tantra.indicators.volatility.atr import Atr

    assert isinstance(Keltner()._rust, _tantra.RustKeltner)
    assert isinstance(ChandelierExit()._rust, _tantra.RustChandelier)
    assert ChandelierExit(include_first_bar=False)._rust is None

    # distinct ema length / atr length vs. the Python Ema+Atr composition
    k = Keltner(5, 3, Decimal(2))
    ema, atr = Ema(5, seed="first"), Atr(3, include_first_bar=True)
    for i in range(30):
        c = Decimal(100 + (i * 7) % 11)
        h, lo = c + 2, c - 1
        got = k.update(h, lo, c)
        m, a = ema.update(c), atr.update(h, lo, c)
        if m is None or a is None:
            assert got is None
            continue
        assert got is not None
        assert abs(got.middle - m) <= Decimal("1e-12")
        assert abs(got.upper - (m + 2 * a)) <= Decimal("1e-12")
        assert abs(got.lower - (m - 2 * a)) <= Decimal("1e-12")

    with pytest.raises(ValueError, match="mult must be >= 0"):
        Keltner(mult=Decimal(-1))
    with pytest.raises(ValueError, match="mult must be >= 0"):
        ChandelierExit(mult=Decimal(-1))
