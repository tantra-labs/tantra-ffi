# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Average true range (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "atr",
    "volatility",
    inputs=("high", "low", "close"),
    warmup=lambda s: s.period + (0 if s.include_first_bar else 1),
)
class Atr(Indicator):
    """Wilder ATR. By default the first true range needs a previous close, so the first
    value appears after ``period + 1`` bars; ``include_first_bar=True`` (Jesse) uses
    high - low for the first bar, giving the first value after ``period`` bars."""

    def __init__(self, period: int = 14, include_first_bar: bool = False) -> None:
        self.period = _check(period)
        self.include_first_bar = include_first_bar
        self._rust = _tantra.RustAtr(period, include_first_bar)
        self.value: Decimal | None = None

    def update(self, high: Decimal, low: Decimal, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close)
        )
        if r is not None:
            self.value = r
        return self.value
