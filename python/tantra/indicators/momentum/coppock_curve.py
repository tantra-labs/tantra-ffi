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
    "coppock_curve",
    "momentum",
    warmup=lambda s: max(s.long_roc, s.short_roc) + s.wma_length,
)
class CoppockCurve(Indicator):
    """Coppock Curve (TradingView): WMA(ROC(long_roc) + ROC(short_roc), wma_length), ROC in percent."""

    def __init__(
        self, wma_length: int = 10, long_roc: int = 14, short_roc: int = 11
    ) -> None:
        self.wma_length = _check(wma_length)
        self.long_roc = _check(long_roc)
        self.short_roc = _check(short_roc)
        self._rust = _tantra.RustCoppockCurve(wma_length, long_roc, short_roc)

    def update(self, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close))
        return r
