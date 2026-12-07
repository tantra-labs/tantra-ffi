# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "mass_index", "volatility", inputs=("high", "low"), warmup=lambda s: s.period
)
class MassIndex(Indicator):
    """Mass Index (Dorsey): rolling sum over ``period`` of EMA9(high-low) / EMA9(EMA9(high-low)).

    EMAs are first-value seeded, so a ratio exists from bar 1 and the first value is on bar
    ``period``; a zero denominator gives a ratio of 0. Above 27 is the classic reversal bulge.
    Delegated to the Rust twin (root gap 0016).
    """

    def __init__(self, period: int = 25) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustMassIndex(period)

    def update(self, high: Decimal, low: Decimal) -> Decimal | None:
        return self._rust.update(to_decimal(high), to_decimal(low))
