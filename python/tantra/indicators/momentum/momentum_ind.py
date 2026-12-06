# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("momentum", "momentum", warmup=lambda s: s.length + 1)
class Momentum(Indicator):
    """Momentum (TradingView): x - x[length] (price difference, not percent)."""

    def __init__(self, length: int = 10) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustMomentum(length)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
