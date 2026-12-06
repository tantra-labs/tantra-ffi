# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "williams_r", "momentum", inputs=("high", "low", "close"), warmup=lambda s: s.length
)
class WilliamsR(Indicator):
    """Williams %R (TradingView): 100 * (close - highest high) / (highest high - lowest low), range -100..0.

    A flat window (zero range) returns -50 (midpoint).
    """

    def __init__(self, length: int = 14) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustWilliamsR(length)

    def update(self, high: Decimal, low: Decimal, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close)
        )
        return r
