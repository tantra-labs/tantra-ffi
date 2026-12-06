# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""RSI (momentum family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("rsi", "momentum", warmup=lambda s: s.period + 1)
class Rsi(Indicator):
    """Wilder RSI; first value after ``period + 1`` inputs. A window with no losses is 100."""

    def __init__(self, period: int = 14) -> None:
        self.period = _check(period)
        self._rust = _tantra.RustRsi(period)
        self.value: Decimal | None = None

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        if r is not None:
            self.value = r
        return r
