# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Rolling Pearson correlation of price with a benchmark (statistical family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@indicator(
    "correlation",
    "statistical",
    inputs=("close", "benchmark"),
    warmup=lambda s: s.length,
)
class Correlation(Indicator):
    """Pearson correlation of close vs benchmark PRICES over ``length`` bars.

    Matches TradingView ``ta.correlation``.
    Returns 0.0 when either window has zero variance. Delegated to the Rust twin (root gap
    0016): exact two-pass sums, no NaN passthrough (non-finite input is rejected at the boundary).
    """

    def __init__(self, length: int = 20) -> None:
        if length < 2:
            raise ValueError(f"length must be >= 2, got {length}")
        self.length = length
        self._rust = _tantra.RustCorrelation(length)

    def update(self, close: Decimal, benchmark: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close), to_decimal(benchmark))
        return r
