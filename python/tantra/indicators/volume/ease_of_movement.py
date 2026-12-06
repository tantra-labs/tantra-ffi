# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Ease of movement."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "ease_of_movement",
    "volume",
    inputs=("high", "low", "close", "volume"),
    warmup=lambda s: s.period + 1,
)
class EaseOfMovement(Indicator):
    """Ease of movement (TradingView): SMA(divisor * change(hl2) * (high-low) / volume, n); a bar with zero volume contributes 0."""

    def __init__(self, period: int = 14, divisor: Decimal = Decimal(10000)) -> None:
        self.period = _check(period)
        divisor = to_decimal(divisor)
        if divisor <= 0:
            raise ValueError(f"divisor must be > 0, got {divisor}")
        self.divisor = divisor
        self._rust = _tantra.RustEaseOfMovement(period, divisor)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal, volume: Decimal
    ) -> Decimal | None:
        r: Decimal | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(volume)
        )
        return r
