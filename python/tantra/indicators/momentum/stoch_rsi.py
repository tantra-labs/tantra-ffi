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
class StochRsiValue:
    k: Decimal
    d: Decimal


@indicator(
    "stoch_rsi",
    "momentum",
    outputs=("k", "d"),
    warmup=lambda s: s.rsi_length + s.stoch_length + s.k_smooth + s.d_smooth - 2,
)
class StochRsi(Indicator):
    """Stochastic RSI (TradingView): stochastic of Wilder RSI over ``stoch_length``, K = SMA(raw, k_smooth), D = SMA(K, d_smooth).

    raw = 100 * (rsi - min rsi) / (max rsi - min rsi); a flat RSI window gives 0.
    """

    def __init__(
        self,
        rsi_length: int = 14,
        stoch_length: int = 14,
        k_smooth: int = 3,
        d_smooth: int = 3,
    ) -> None:
        self.rsi_length = _check(rsi_length)
        self.stoch_length = _check(stoch_length)
        self.k_smooth = _check(k_smooth)
        self.d_smooth = _check(d_smooth)
        self._rust = _tantra.RustStochRsi(rsi_length, stoch_length, k_smooth, d_smooth)

    def update(self, close: Decimal) -> StochRsiValue | None:
        r = self._rust.update(to_decimal(close))
        return None if r is None else StochRsiValue(*r)
