# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(slots=True)
class ElderRayValue:
    bull_power: Decimal
    bear_power: Decimal


@indicator(
    "elder_ray",
    "momentum",
    inputs=("high", "low", "close"),
    outputs=("bull_power", "bear_power"),
    warmup=lambda s: 1,
)
class ElderRay(Indicator):
    """Elder Ray: bull_power = high - EMA(close, period), bear_power = low - EMA(close, period).

    The EMA is first-value seeded (alpha = 2/(period+1)), so the first value is on bar 1.
    Delegated to the Rust twin (root gap 0016).
    """

    def __init__(self, period: int = 13) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustElderRay(period)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal
    ) -> ElderRayValue | None:
        r = self._rust.update(to_decimal(high), to_decimal(low), to_decimal(close))
        return ElderRayValue(*r) if r is not None else None
