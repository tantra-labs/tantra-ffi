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
class TsiValue:
    tsi: Decimal
    signal: Decimal


@indicator(
    "tsi",
    "momentum",
    outputs=("tsi", "signal"),
    warmup=lambda s: s.long_length + s.short_length + s.signal_length - 1,
)
class Tsi(Indicator):
    """True Strength Index (TradingView): 100 * EMA_short(EMA_long(dx)) / EMA_short(EMA_long(|dx|)), dx = close change.

    EMAs are SMA-seeded (TradingView ta.ema); signal = EMA(tsi, signal_length). Zero denominator gives 0.
    """

    def __init__(
        self, long_length: int = 25, short_length: int = 13, signal_length: int = 13
    ) -> None:
        self.long_length = _check(long_length)
        self.short_length = _check(short_length)
        self.signal_length = _check(signal_length)
        self._rust = _tantra.RustTsi(long_length, short_length, signal_length)

    def update(self, close: Decimal) -> TsiValue | None:
        r = self._rust.update(to_decimal(close))
        return None if r is None else TsiValue(*r)
