# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Triple exponential moving average."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("tema", "moving_average", warmup=lambda s: 3 * s.period - 2)
class Tema(Indicator):
    """TEMA = 3*EMA1 - 3*EMA2 + EMA3 (EMA of EMA of EMA); SMA-seeded EMAs."""

    def __init__(self, period: int = 9) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustTema(period)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
