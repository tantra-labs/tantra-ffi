# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Parabolic SAR."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@indicator("parabolic_sar", "trend", inputs=("high", "low"), warmup=lambda s: 2)
class ParabolicSar(Indicator):
    """Wilder's Parabolic SAR: sar += af*(ep - sar); af starts at ``start``, grows by
    ``increment`` on each new extreme point, capped at ``maximum``.

    Delegates to the Rust twin (root gap 0016): the second bar starts a long trend at the first
    bar's low; on reversal SAR jumps to the prior extreme point.
    """

    def __init__(
        self,
        start: Decimal = Decimal("0.02"),
        increment: Decimal = Decimal("0.02"),
        maximum: Decimal = Decimal("0.2"),
    ) -> None:
        start, increment, maximum = (
            to_decimal(start),
            to_decimal(increment),
            to_decimal(maximum),
        )
        if start <= 0 or increment <= 0:
            raise ValueError("start and increment must be > 0")
        if maximum < start:
            raise ValueError(f"maximum must be >= start, got {maximum} < {start}")
        self.start, self.increment, self.maximum = start, increment, maximum
        self._rust = _tantra.RustParabolicSar(start, increment, maximum)

    def update(self, high: Decimal, low: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(high), to_decimal(low))
        return r
