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
class KstValue:
    kst: Decimal
    signal: Decimal


@indicator(
    "kst",
    "momentum",
    outputs=("kst", "signal"),
    warmup=lambda s: (
        max(
            a + b
            for a, b in zip(
                (s.roc1, s.roc2, s.roc3, s.roc4), (s.sma1, s.sma2, s.sma3, s.sma4)
            )
        )
        + s.signal
        - 1
    ),
)
class Kst(Indicator):
    """Know Sure Thing (TradingView): 1*SMA(ROC1,S1) + 2*SMA(ROC2,S2) + 3*SMA(ROC3,S3) + 4*SMA(ROC4,S4); signal = SMA(kst, signal).
    Delegated to the Rust twin (root gap 0016).

    Defaults ROC 10/15/20/30, SMA 10/10/10/15, signal 9. ROC is percent (see ``roc``).
    """

    def __init__(
        self,
        roc1: int = 10,
        roc2: int = 15,
        roc3: int = 20,
        roc4: int = 30,
        sma1: int = 10,
        sma2: int = 10,
        sma3: int = 10,
        sma4: int = 15,
        signal: int = 9,
    ) -> None:
        self.roc1, self.roc2, self.roc3, self.roc4 = (
            _check(roc1),
            _check(roc2),
            _check(roc3),
            _check(roc4),
        )
        self.sma1, self.sma2, self.sma3, self.sma4 = (
            _check(sma1),
            _check(sma2),
            _check(sma3),
            _check(sma4),
        )
        self.signal = _check(signal)
        self._rust = _tantra.RustKst(
            [roc1, roc2, roc3, roc4], [sma1, sma2, sma3, sma4], signal
        )

    def update(self, close: Decimal) -> KstValue | None:
        r = self._rust.update(to_decimal(close))
        return KstValue(*r) if r is not None else None
