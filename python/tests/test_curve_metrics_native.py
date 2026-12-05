"""Native exact-Decimal curve metrics (gap 0015 step 4/6a)."""

from __future__ import annotations

from decimal import Decimal, localcontext
from itertools import pairwise

from hypothesis import given, settings
from hypothesis import strategies as st
from tantra.algo_analytics.metrics import curve_sharpe_max_drawdown, sharpe_ratio


def _reference(values: list[Decimal], ppy: int) -> tuple[Decimal, Decimal]:
    with localcontext() as ctx:
        ctx.prec = 40
        return _reference_impl(values, ppy)


def _reference_impl(values: list[Decimal], ppy: int) -> tuple[Decimal, Decimal]:
    rets = [b / a - 1 for a, b in pairwise(values) if a > 0]
    n = len(rets)
    mean = sum(rets) / n
    var = sum((r - mean) ** 2 for r in rets) / (n - 1)
    sharpe = mean / var.sqrt() * Decimal(ppy).sqrt()
    peak, dd = values[0], Decimal(0)
    for v in values:
        peak = max(peak, v)
        dd = max(dd, (peak - v) / peak)
    return sharpe, dd


def test_golden_small_curve() -> None:
    vals = [Decimal(x) for x in (100, 102, 101, 105, 103)]
    exp_s, exp_dd = _reference(vals, 252)
    s, dd = curve_sharpe_max_drawdown(vals, 252)
    assert abs(s - exp_s) < Decimal("1e-9")
    assert abs(dd - exp_dd) < Decimal("1e-9")
    assert dd > 0


def test_flat_curve_sharpe_zero() -> None:
    assert curve_sharpe_max_drawdown([100, 100, 100, 100]) == (Decimal(0), Decimal(0))


def test_too_few_points() -> None:
    assert curve_sharpe_max_drawdown([]) == (Decimal(0), Decimal(0))
    assert curve_sharpe_max_drawdown(["100"]) == (Decimal(0), Decimal(0))


@settings(max_examples=50, deadline=None)
@given(st.lists(st.integers(min_value=50, max_value=200), min_size=4, max_size=30))
def test_agrees_with_float_sharpe(xs: list[int]) -> None:
    s, _ = curve_sharpe_max_drawdown(xs, 252)
    f = sharpe_ratio([float(x) for x in xs])
    assert abs(float(s) - f) <= 1e-6 * max(1.0, abs(f))
