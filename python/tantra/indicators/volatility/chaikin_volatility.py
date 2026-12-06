# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Chaikin volatility (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "chaikin_volatility",
    "volatility",
    inputs=("high", "low"),
    warmup=lambda s: s.length + s.roc_length,
)
class ChaikinVolatility(Indicator):
    """Chaikin volatility: percent rate of change over ``roc_length`` of the SMA-seeded EMA(high - low, length).

    A zero EMA ``roc_length`` bars ago returns 0.0."""

    def __init__(self, length: int = 10, roc_length: int = 10) -> None:
        self.length, self.roc_length = _check(length), _check(roc_length)
        self._rust = _tantra.RustChaikinVolatility(length, roc_length)

    def update(self, high: Decimal, low: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(high), to_decimal(low))
        return r
