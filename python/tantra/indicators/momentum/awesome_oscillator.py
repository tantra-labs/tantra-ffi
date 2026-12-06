# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "awesome_oscillator",
    "momentum",
    inputs=("high", "low"),
    warmup=lambda s: max(s.fast, s.slow),
)
class AwesomeOscillator(Indicator):
    """Awesome Oscillator: SMA(fast) - SMA(slow) of the median price (high + low) / 2."""

    def __init__(self, fast: int = 5, slow: int = 34) -> None:
        self.fast = _check(fast)
        self.slow = _check(slow)
        self._rust = _tantra.RustAwesomeOscillator(fast, slow)

    def update(self, high: Decimal, low: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(high), to_decimal(low))
        return r
