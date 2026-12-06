# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Advance/Decline line (breadth family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@indicator(
    "advance_decline_line",
    "breadth",
    inputs=("advances", "declines"),
    warmup=lambda s: 1,
)
class AdvanceDeclineLine(Indicator):
    """Cumulative sum of (advances - declines); starts at the first bar's net advances."""

    def __init__(self) -> None:
        self._rust = _tantra.RustAdvanceDeclineLine()

    def update(self, advances: Decimal, declines: Decimal) -> Decimal:
        r: Decimal = self._rust.update(to_decimal(advances), to_decimal(declines))
        return r
