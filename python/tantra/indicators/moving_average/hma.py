# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Hull moving average."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("hma", "moving_average", warmup=lambda s: s.period + s._root - 1)
class Hma(Indicator):
    """Hull MA: WMA(2*WMA(x, n//2) - WMA(x, n), round(sqrt(n))) (TradingView ta.hma); delegates to the Rust twin (root gap 0016)."""

    def __init__(self, period: int = 9) -> None:
        self.period = _check(period)
        self._root = max(1, int(Decimal(period).sqrt().to_integral_value(rounding=ROUND_HALF_UP)))
        self._rust = _tantra.RustHullMa(period)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
