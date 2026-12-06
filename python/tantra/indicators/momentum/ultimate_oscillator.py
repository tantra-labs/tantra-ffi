# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._rolling import RollingSum
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "ultimate_oscillator",
    "momentum",
    inputs=("high", "low", "close"),
    warmup=lambda s: max(s.fast, s.middle, s.slow) + 1,
)
class UltimateOscillator(Indicator):
    """Ultimate Oscillator (TradingView): 100 * (4*A_fast + 2*A_middle + A_slow) / 7, A_n = sum(BP, n) / sum(TR, n).

    BP = close - min(low, prev close); TR = max(high, prev close) - min(low, prev close).
    The first bar has no previous close and is skipped. A zero TR sum makes that average 0.
    """

    def __init__(self, fast: int = 7, middle: int = 14, slow: int = 28) -> None:
        self.fast, self.middle, self.slow = _check(fast), _check(middle), _check(slow)
        self._prev: Decimal | None = None
        # The default 7/14/28 horizons delegate to the Rust twin (root gap 0016).
        self._rust = (
            _tantra.RustUltimateOscillator() if (fast, middle, slow) == (7, 14, 28) else None
        )
        self._bp_fast, self._tr_fast = RollingSum(fast), RollingSum(fast)
        self._bp_middle, self._tr_middle = RollingSum(middle), RollingSum(middle)
        self._bp_slow, self._tr_slow = RollingSum(slow), RollingSum(slow)

    def update(self, high: Decimal, low: Decimal, close: Decimal) -> Decimal | None:
        high, low, close = to_decimal(high), to_decimal(low), to_decimal(close)
        if self._rust is not None:
            r: Decimal | None = self._rust.update(high, low, close)
            return r
        prev, self._prev = self._prev, close
        if prev is None:
            return None
        lo, hi = min(low, prev), max(high, prev)
        bp, tr = close - lo, hi - lo
        bf = self._bp_fast.update(bp)
        tf = self._tr_fast.update(tr)
        bm = self._bp_middle.update(bp)
        tm = self._tr_middle.update(tr)
        bs = self._bp_slow.update(bp)
        ts = self._tr_slow.update(tr)
        if (
            bf is None
            or tf is None
            or bm is None
            or tm is None
            or bs is None
            or ts is None
        ):
            return None
        af = bf / tf if tf != 0 else Decimal(0)
        am = bm / tm if tm != 0 else Decimal(0)
        as_ = bs / ts if ts != 0 else Decimal(0)
        return Decimal(100) * (4 * af + 2 * am + as_) / 7
