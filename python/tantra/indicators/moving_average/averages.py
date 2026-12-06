# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Moving averages."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal
from typing import Any  # mirror accommodation (gap 0006)

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("sma", "moving_average", warmup=lambda s: s.period)
class Sma(Indicator):
    def __init__(self, period: int = 5) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustSma(period)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r


@indicator(
    "ema", "moving_average", warmup=lambda s: 1 if s.seed == "first" else s.period
)
class Ema(Indicator):
    """EMA with alpha = 2/(period+1).

    ``seed="sma"`` (TA-Lib) starts from the SMA of the first ``period`` values;
    ``seed="first"`` (Jesse) starts from the first value, so it is valid from bar 0.
    """

    def __init__(self, period: int = 5, seed: str = "sma") -> None:
        self.period = _check(period)
        if seed not in ("sma", "first"):
            raise ValueError(f"seed must be 'sma' or 'first', got {seed!r}")
        self.seed = seed
        self._rust = _tantra.RustEma(period, seed)
        self.value: Decimal | None = None

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        if r is not None:
            self.value = r
        return r


@indicator("rma", "moving_average", warmup=lambda s: s.period)
class Rma(Indicator):
    """Wilder's smoothing: SMA seed, then ``(prev * (n - 1) + x) / n``."""

    def __init__(self, period: int = 14) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustRma(period)
        self.value: Decimal | None = None

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        if r is not None:
            self.value = r
        return r


@indicator("wma", "moving_average", warmup=lambda s: s.period)
class Wma(Indicator):
    """Linearly weighted moving average (newest value has the largest weight).

    Weights are ``1..period`` oldest to newest. Exact under ``Decimal`` and delegated to the
    Rust twin (root gap 0016); non-finite inputs are rejected at the boundary.
    """

    def __init__(self, period: int = 5) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustWma(period)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r


_MA_KINDS = {"sma": Sma, "ema": Ema, "rma": Rma, "wma": Wma}


def make_ma(kind: str, period: int) -> Any:  # mirror accommodation (gap 0006)
    """Moving-average factory: ``kind`` is one of sma, ema, rma (Wilder), wma."""
    try:
        return _MA_KINDS[kind](period)
    except KeyError:
        raise ValueError(
            f"unknown moving average {kind!r}; choose from {sorted(_MA_KINDS)}"
        ) from None
