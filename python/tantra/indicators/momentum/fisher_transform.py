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
class FisherValue:
    fisher: Decimal
    trigger: Decimal


@indicator(
    "fisher_transform",
    "momentum",
    inputs=("high", "low"),
    outputs=("fisher", "trigger"),
    warmup=lambda s: s.length,
)
class FisherTransform(Indicator):
    """Fisher Transform (TradingView): fisher = 0.5*ln((1+v)/(1-v)) + 0.5*fisher[1]; trigger = fisher[1].

    v = clamp(0.66*((hl2 - low_n)/max(high_n - low_n, 0.001) - 0.5) + 0.67*v[1], -0.999, 0.999), hl2 = (high+low)/2,
    high_n/low_n the extremes of hl2 over ``length``. Previous values start at 0 (Pine ``nz``). Delegated to the Rust twin (root gap 0016).
    """

    def __init__(self, length: int = 9) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustFisher(length)

    def update(self, high: Decimal, low: Decimal) -> FisherValue | None:
        r = self._rust.update(to_decimal(high), to_decimal(low))
        return FisherValue(*r) if r is not None else None
