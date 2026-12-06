# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Kaufman adaptive moving average."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("kama", "moving_average", warmup=lambda s: s.period + 1)
class Kama(Indicator):
    """KAMA: er=|c-c[n]|/sum|dc|; sc=(er*(2/(fast+1)-2/(slow+1))+2/(slow+1))^2; k += sc*(c-k).

    Seeded with the close just before the first computed bar, so the first value
    appears after ``period + 1`` bars. Zero total movement gives er = 0.
    """

    def __init__(self, period: int = 10, fast: int = 2, slow: int = 30) -> None:
        self.period = _check(period)
        if not 0 < _check(fast) < _check(slow):
            raise ValueError(f"fast must be less than slow, got {fast} and {slow}")
        self.fast, self.slow = fast, slow
        self._rust = _tantra.RustKama(period, fast, slow)
        self.value: Decimal | None = None

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        if r is not None:
            self.value = r
        return r
