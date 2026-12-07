# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Ichimoku cloud (trend family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "ichimoku",
    "trend",
    inputs=("high", "low"),
    outputs=("span_a", "span_b"),
    warmup=lambda s: max(s._n) + s._disp - 1,
)
class Ichimoku(Indicator):
    """Ichimoku cloud as plotted on the current bar: spans computed ``displacement - 1``
    bars earlier (the standard convention, matching Jesse). ``update`` returns
    ``(span_a, span_b)`` or ``None`` until warm. Delegated to the Rust twin (root gap 0016)."""

    def __init__(
        self,
        tenkan: int = 9,
        kijun: int = 26,
        senkou_b: int = 52,
        displacement: int = 26,
    ) -> None:
        self._n = (_check(tenkan), _check(kijun), _check(senkou_b))
        self._disp = _check(displacement)
        self._rust = _tantra.RustIchimoku(tenkan, kijun, senkou_b, displacement)

    def update(self, high: Decimal, low: Decimal) -> tuple[Decimal, Decimal] | None:
        return self._rust.update(to_decimal(high), to_decimal(low))
