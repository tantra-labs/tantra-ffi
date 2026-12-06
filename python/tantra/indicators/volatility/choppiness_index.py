# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Choppiness index (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@indicator(
    "choppiness_index",
    "volatility",
    inputs=("high", "low", "close"),
    warmup=lambda s: s.length,
)
class ChoppinessIndex(Indicator):
    """Choppiness index = 100 * log10(sum(TR, n) / (highest high - lowest low)) / log10(n).

    The first bar's true range is high - low (TradingView). Values near 100 are choppy, near 0 trending.
    A zero-range window returns 0.0.
    Delegated to the Rust twin (root gap 0016; log10 parity tolerance 1e-12). ``length`` must be >= 2."""

    def __init__(self, length: int = 14) -> None:
        if length < 2:
            raise ValueError(f"length must be >= 2, got {length}")
        self.length = length
        self._rust = _tantra.RustChoppinessIndex(length)

    def update(self, high: Decimal, low: Decimal, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close)
        )
        return r
