# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Donchian channel (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class DonchianValue:
    upper: Decimal
    lower: Decimal


@indicator(
    "donchian",
    "volatility",
    inputs=("high", "low"),
    outputs=("upper", "lower"),
    warmup=lambda s: s.period,
)
class Donchian(Indicator):
    """Highest high / lowest low over the last ``period`` bars, including the current one."""

    def __init__(self, period: int = 20) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustDonchian(period)

    def update(self, high: Decimal, low: Decimal) -> DonchianValue | None:
        r = self._rust.update(to_decimal(high), to_decimal(low))
        return None if r is None else DonchianValue(*r)
