# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Rescaled-range Hurst exponent (statistical family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@indicator("hurst_exponent", "statistical", warmup=lambda s: s.length)
class HurstExponent(Indicator):
    """Single-window R/S Hurst estimate over the last ``length`` closes.

    Uses the n = length-1 price increments: R = max - min of the cumulative mean-adjusted
    sums, S = population stdev of increments, H = ln(R/S) / ln(n), clamped to [0, 1].
    Returns 0.5 (random walk) when S or R is 0. Simple estimator, biased for short windows.
    Delegated to the Rust twin (root gap 0016; ln parity tolerance 1e-12).
    """

    def __init__(self, length: int = 100) -> None:
        if length < 8:
            raise ValueError(f"length must be >= 8, got {length}")
        self.length = length
        self._rust = _tantra.RustHurstExponent(length)

    def update(self, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close))
        return r
