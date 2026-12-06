# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Klinger volume oscillator."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@dataclass(slots=True)
class KlingerValue:
    klinger: Decimal
    signal: Decimal


@indicator(
    "klinger_oscillator",
    "volume",
    inputs=("high", "low", "close", "volume"),
    outputs=("klinger", "signal"),
    warmup=lambda s: max(s.fast, s.slow) + s.signal,
)
class KlingerOscillator(Indicator):
    """Klinger oscillator (TradingView form): signed volume = +V if hlc3 >= previous hlc3 else -V;
    klinger = EMA(sv, fast) - EMA(sv, slow); signal = EMA(klinger, signal). EMAs are SMA-seeded;
    the first bar has no previous hlc3 so signed volume starts on bar 2.
    Delegated to the Rust twin (root gap 0016)."""

    def __init__(self, fast: int = 34, slow: int = 55, signal: int = 13) -> None:
        self.fast, self.slow, self.signal = _check(fast), _check(slow), _check(signal)
        self._rust = _tantra.RustKlingerOscillator(fast, slow, signal)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal, volume: Decimal
    ) -> KlingerValue | None:
        r: tuple[Decimal, Decimal] | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close), to_decimal(volume)
        )
        return None if r is None else KlingerValue(*r)
