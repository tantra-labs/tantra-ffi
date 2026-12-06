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
class RvgiValue:
    rvgi: Decimal
    signal: Decimal


@indicator(
    "relative_vigor_index",
    "momentum",
    inputs=("open", "high", "low", "close"),
    outputs=("rvgi", "signal"),
    warmup=lambda s: s.length + 6,
)
class RelativeVigorIndex(Indicator):
    """Relative Vigor Index (TradingView RVGI): SMA(SWMA(close-open), n) / SMA(SWMA(high-low), n); signal = SWMA(rvgi).

    SWMA weights the last four values 1,2,2,1 (/6, newest last). A zero denominator gives 0.
    """

    def __init__(self, length: int = 10) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustRelativeVigorIndex(length)

    def update(
        self, open: Decimal, high: Decimal, low: Decimal, close: Decimal
    ) -> RvgiValue | None:
        r = self._rust.update(
            to_decimal(open), to_decimal(high), to_decimal(low), to_decimal(close)
        )
        return None if r is None else RvgiValue(*r)
