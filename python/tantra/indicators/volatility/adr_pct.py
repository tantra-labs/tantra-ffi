# wheel surface (ex 0006 / market 0007): Decimal-canonical ADR% indicator

"""Average Daily Range Percent (volatility family)."""

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "adr_pct",
    "volatility",
    inputs=("high", "low"),
    warmup=lambda s: s.period,
)
class AdrPct(Indicator):
    """Average Daily Range %: ``100 * (mean(high / low) - 1)`` over ``period`` bars."""

    def __init__(self, period: int = 20) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustAdrPct(period)
        self.value: Decimal | None = None

    def update(self, high: Decimal, low: Decimal) -> Decimal | None:  # type: ignore[override]
        r: Decimal | None = self._rust.update(to_decimal(high), to_decimal(low))
        if r is not None:
            self.value = r
        return r
