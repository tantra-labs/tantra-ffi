# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Rolling beta against a benchmark (statistical family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@indicator(
    "beta", "statistical", inputs=("close", "benchmark"), warmup=lambda s: s.length + 1
)
class Beta(Indicator):
    """Slope of asset simple returns on benchmark simple returns over ``length`` returns.

    beta = cov(asset, bench) / var(bench); needs length+1 prices. Returns 0.0 if the
    benchmark return variance is zero. Benchmark is e.g. NIFTY 50.

    O(1) per update (``RollingPairMoments`` over the returns); NaN while a non-finite or
    ``|v| > 1e150`` return is in either window (the old code returned 0.0 when only the benchmark
    window was non-finite), exact again once it has left.
    """

    def __init__(self, length: int = 60) -> None:
        if length < 2:
            raise ValueError(f"length must be >= 2, got {length}")
        self.length = length
        self._rust = _tantra.RustBeta(length)

    def update(self, close: Decimal, benchmark: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close), to_decimal(benchmark))
        return r
