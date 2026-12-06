# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("roc", "momentum", warmup=lambda s: s.length + 1)
class Roc(Indicator):
    """Rate of change (TradingView): 100 * (x - x[length]) / x[length], in percent.

    A zero base value gives no value (``None``), as in the Rust twin (root gap 0016).
    """

    def __init__(self, length: int = 9) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustRoc(length)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
