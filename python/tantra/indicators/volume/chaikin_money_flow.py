# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Chaikin money flow."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "chaikin_money_flow",
    "volume",
    inputs=("high", "low", "close", "volume"),
    warmup=lambda s: s.period,
)
class ChaikinMoneyFlow(Indicator):
    """Chaikin money flow: sum(CLV*volume, n) / sum(volume, n); 0 when the window volume is 0."""

    def __init__(self, period: int = 20) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustChaikinMoneyFlow(period)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal, volume: Decimal
    ) -> Decimal | None:
        r: Decimal | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close), to_decimal(volume)
        )
        return r
