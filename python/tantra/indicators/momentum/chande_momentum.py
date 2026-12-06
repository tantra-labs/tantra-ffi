# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("cmo", "momentum", warmup=lambda s: s.length + 1)
class ChandeMomentum(Indicator):
    """Chande Momentum Oscillator (TradingView): 100 * (sum of gains - sum of losses) / (sum of gains + sum of losses) over ``length`` changes.

    Simple sums (no Wilder smoothing); range -100..100. No movement at all gives 0.
    """

    def __init__(self, length: int = 9) -> None:
        self.length = _check(length)
        self._rust = _tantra.RustCmo(length)

    def update(self, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close))
        return r
