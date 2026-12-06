# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Bollinger bands (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._rolling import RollingMoments
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class BollingerValue:
    upper: Decimal
    middle: Decimal
    lower: Decimal


@indicator(
    "bollinger",
    "volatility",
    outputs=("upper", "middle", "lower"),
    warmup=lambda s: s.period,
)
class Bollinger(Indicator):
    """Bands at ``mult`` (upper) and ``mult_lower`` (default ``mult``) population
    standard deviations around the SMA."""

    def __init__(
        self,
        period: int = 20,
        mult: Decimal = Decimal(2),
        mult_lower: Decimal | None = None,
    ) -> None:
        self.period = _check(period)
        mult = to_decimal(mult)
        self.mult_lower = mult if mult_lower is None else to_decimal(mult_lower)
        if mult < 0 or self.mult_lower < 0:
            raise ValueError("band multipliers must be >= 0")
        self.mult = mult
        # Rust handle only when both bands use the same multiplier.
        self._rust = (
            _tantra.RustBollinger(period, mult) if self.mult_lower == mult else None
        )
        self._m = RollingMoments(period) if self._rust is None else None

    def update(self, x: Decimal) -> BollingerValue | None:
        if self._rust is not None:
            b = self._rust.update(to_decimal(x))
            return None if b is None else BollingerValue(b[0], b[1], b[2])
        assert self._m is not None
        r = self._m.update_raw(x)
        if r is None:
            return None
        mean, _, std = r
        return BollingerValue(
            mean + self.mult * std, mean, mean - self.mult_lower * std
        )
