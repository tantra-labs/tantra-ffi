# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Williams fractals (support_resistance family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class WilliamsFractalsValue:
    up: Decimal
    down: Decimal


@indicator(
    "williams_fractals",
    "support_resistance",
    inputs=("high", "low"),
    outputs=("up", "down"),
    warmup=lambda s: 5,
)
class WilliamsFractals(Indicator):
    """5-bar Williams fractals, confirmed two bars late; flags 1.0/0.0 refer to bar t-2.

    up = 1.0 if high[t-2] is strictly greater than the two highs on each side;
    down = 1.0 if low[t-2] is strictly lower than the two lows on each side.
    """

    def __init__(self) -> None:
        self._rust = _tantra.RustWilliamsFractals()

    def update(self, high: Decimal, low: Decimal) -> WilliamsFractalsValue | None:
        r: tuple[bool, bool] | None = self._rust.update(
            to_decimal(high), to_decimal(low)
        )
        if r is None:
            return None
        up, down = r
        return WilliamsFractalsValue(
            Decimal(1) if up else Decimal(0),
            Decimal(1) if down else Decimal(0),
        )
