# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""SuperTrend."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class SupertrendValue:
    value: Decimal
    direction: (
        Decimal  # +1 uptrend (value is the lower band), -1 downtrend (upper band)
    )


@indicator(
    "supertrend",
    "trend",
    inputs=("high", "low", "close"),
    outputs=("value", "direction"),
    warmup=lambda s: s.atr_period,
)
class Supertrend(Indicator):
    """SuperTrend (TradingView): bands = hl2 -/+ factor*ATR (Wilder, first TR = high-low),
    ratcheted against the previous close; direction flips when close crosses the active band.

    The first value starts in a downtrend (TradingView convention), after ``atr_period`` bars.
    """

    def __init__(self, atr_period: int = 10, factor: Decimal = Decimal(3)) -> None:
        factor = to_decimal(factor)
        if factor <= 0:
            raise ValueError(f"factor must be > 0, got {factor}")
        self.atr_period, self.factor = atr_period, factor
        self._rust = _tantra.RustSupertrend(atr_period, factor)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal
    ) -> SupertrendValue | None:
        r = self._rust.update(to_decimal(high), to_decimal(low), to_decimal(close))
        if r is None:
            return None
        value, up = r
        return SupertrendValue(value, Decimal(1 if up else -1))
