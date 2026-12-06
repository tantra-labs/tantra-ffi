# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""MACD (trend family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class MacdValue:
    macd: Decimal
    signal: Decimal
    histogram: Decimal


@indicator(
    "macd",
    "trend",
    outputs=("macd", "signal", "histogram"),
    warmup=lambda s: s.slow + s.signal - 1 if s.seed == "sma" else 1,
)
class Macd(Indicator):
    def __init__(
        self, fast: int = 12, slow: int = 26, signal: int = 9, seed: str = "sma"
    ) -> None:
        if not 0 < _check(fast) < _check(slow):
            raise ValueError(f"fast must be less than slow, got {fast} and {slow}")
        if seed not in ("sma", "first"):
            raise ValueError(f"seed must be 'sma' or 'first', got {seed!r}")
        self.fast, self.slow, self.signal, self.seed = fast, slow, _check(signal), seed
        self._rust = _tantra.RustMacd(fast, slow, signal, seed)

    def update(self, x: Decimal) -> MacdValue | None:
        r = self._rust.update(to_decimal(x))
        return None if r is None else MacdValue(*r)
