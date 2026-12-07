# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class CprValue:
    pivot: Decimal
    bc: Decimal
    tc: Decimal
    width: Decimal


@indicator(
    "cpr",
    "support_resistance",
    inputs=("high", "low", "close"),
    outputs=("pivot", "bc", "tc", "width"),
    warmup=lambda s: 1,
)
class Cpr(Indicator):
    """Central Pivot Range from the H/L/C fed on each call (feed the prior session's bar).

    pivot = (H+L+C)/3, bc = (H+L)/2, tc = 2*pivot - bc, width = |tc - bc|. Stateless per call.
    Delegated to the Rust twin (root gap 0016).
    """

    def __init__(self) -> None:
        self._rust = _tantra.RustCpr()

    def update(self, high: Decimal, low: Decimal, close: Decimal) -> CprValue:
        return CprValue(
            *self._rust.update(to_decimal(high), to_decimal(low), to_decimal(close))
        )
