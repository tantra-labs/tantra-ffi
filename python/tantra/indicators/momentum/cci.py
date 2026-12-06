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
    "cci", "momentum", inputs=("high", "low", "close"), warmup=lambda s: s.length
)
class Cci(Indicator):
    """Commodity Channel Index (TradingView): (tp - SMA(tp)) / (0.015 * mean absolute deviation), tp = (high+low+close)/3.

    Uses the mean absolute deviation about the SMA (not standard deviation). Zero deviation gives 0.
    """

    def __init__(self, length: int = 20) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustCci(length)

    def update(self, high: Decimal, low: Decimal, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close)
        )
        return r
