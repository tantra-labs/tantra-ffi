# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("trix", "momentum", warmup=lambda s: 2)
class Trix(Indicator):
    """TRIX: 100 * (ema3 - ema3[1]) / ema3[1], ema3 = EMA(EMA(EMA(close))) over ``period``.

    EMAs are first-value seeded (alpha = 2/(period+1)), so ema3 exists from bar 1 and the first
    value is on bar 2. A zero previous ema3 yields 0. Delegated to the Rust twin (root gap 0016).
    """

    def __init__(self, period: int = 15) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustTrix(period)

    def update(self, close: Decimal) -> Decimal | None:
        return self._rust.update(to_decimal(close))
