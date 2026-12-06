# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Volatility stop (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class VolatilityStopValue:
    value: Decimal
    direction: Decimal


@indicator(
    "volatility_stop",
    "volatility",
    inputs=("high", "low", "close"),
    outputs=("value", "direction"),
    warmup=lambda s: s.length,
)
class VolatilityStop(Indicator):
    """ATR trailing volatility stop (TradingView 'Volatility Stop'); direction +1 = uptrend (stop below), -1 = downtrend.

    Stop trails the extreme close since the last flip by ``mult * ATR`` (Wilder ATR, first TR = high - low);
    it only ratchets in the trend direction and flips when close crosses it. Starts as an uptrend at the first ATR bar.
    Delegated to the Rust twin (root gap 0016)."""

    def __init__(self, length: int = 20, mult: Decimal = Decimal(2)) -> None:
        self.length = _check(length)
        mult = to_decimal(mult)
        if mult <= 0:
            raise ValueError("mult must be > 0")
        self.mult = mult
        self._rust = _tantra.RustVolatilityStop(length, mult)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal
    ) -> VolatilityStopValue | None:
        r: tuple[Decimal, bool] | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close)
        )
        if r is None:
            return None
        return VolatilityStopValue(r[0], Decimal(1) if r[1] else Decimal(-1))
