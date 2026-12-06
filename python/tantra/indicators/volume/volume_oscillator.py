# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Volume oscillator."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "volume_oscillator",
    "volume",
    inputs=("volume",),
    warmup=lambda s: max(s.short, s.long),
)
class VolumeOscillator(Indicator):
    """Volume oscillator: 100 * (EMA(volume, short) - EMA(volume, long)) / EMA(volume, long); 0 if the long EMA is 0."""

    def __init__(self, short: int = 5, long: int = 10) -> None:
        self.short = _check(short)
        self.long = _check(long)
        self._rust = _tantra.RustVolumeOscillator(short, long)

    def update(self, volume: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(volume))
        return r
