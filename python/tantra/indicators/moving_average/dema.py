# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Double exponential moving average."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("dema", "moving_average", warmup=lambda s: 2 * s.period - 1)
class Dema(Indicator):
    """DEMA = 2*EMA1 - EMA2 where EMA2 = EMA(EMA1); SMA-seeded EMAs, alpha = 2/(n+1)."""

    def __init__(self, period: int = 9) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustDema(period)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
