# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Keltner channels (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class KeltnerValue:
    upper: Decimal
    middle: Decimal
    lower: Decimal


@indicator(
    "keltner",
    "volatility",
    inputs=("high", "low", "close"),
    outputs=("upper", "middle", "lower"),
    warmup=lambda s: s.atr_length,
)
class Keltner(Indicator):
    """Keltner channels: EMA(close, length) +/- mult * Wilder ATR(atr_length) (TradingView defaults).

    Delegated to the Rust ``KeltnerChannels`` twin (root gap 0016).

    The EMA is seeded with the first close (canonical Rust/golden semantics, root gap 0016); ATR includes the first bar's range (Rust semantics), so the first value appears after ``atr_length`` bars."""

    def __init__(
        self, length: int = 20, atr_length: int = 10, mult: Decimal = Decimal(2)
    ) -> None:
        self.length, self.atr_length = _check(length), _check(atr_length)
        mult = to_decimal(mult)
        if mult < 0:
            raise ValueError("mult must be >= 0")
        self.mult = mult
        self._rust = _tantra.RustKeltner(length, atr_length, mult)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal
    ) -> KeltnerValue | None:
        r = self._rust.update(to_decimal(high), to_decimal(low), to_decimal(close))
        return KeltnerValue(*r) if r is not None else None
