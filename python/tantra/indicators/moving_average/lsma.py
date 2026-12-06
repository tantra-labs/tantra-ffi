# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Least-squares (linear regression) moving average."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


def linreg_fit(ys: Sequence[Decimal]) -> tuple[Decimal, Decimal]:
    """Least-squares line through (0, ys[0]) .. (n-1, ys[-1]) as (intercept, slope); n >= 2."""
    n = len(ys)
    sx = Decimal(n * (n - 1)) / 2
    sxx = Decimal((n - 1) * n * (2 * n - 1)) / 6
    sy = sxy = Decimal(0)
    for i, y in enumerate(ys):
        y = to_decimal(y)
        sy += y
        sxy += i * y
    slope = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    return (sy - slope * sx) / n, slope


@indicator("lsma", "moving_average", warmup=lambda s: s.period)
class Lsma(Indicator):
    """LSMA: endpoint of the least-squares line over ``period`` bars, shifted by ``offset`` bars.

    value = intercept + slope * (period - 1 - offset) (TradingView ta.linreg).
    """

    def __init__(self, period: int = 25, offset: int = 0) -> None:
        if period < 2:
            raise ValueError(f"period must be >= 2, got {period}")
        if offset < 0:
            raise ValueError(f"offset must be >= 0, got {offset}")
        self.period, self.offset = period, offset
        self._rust = _tantra.RustLsma(period, offset)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
