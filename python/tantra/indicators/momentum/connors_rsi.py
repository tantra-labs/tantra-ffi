# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

# mirror: kernel-verbatim port (gap 0006)
from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "connors_rsi",
    "momentum",
    warmup=lambda s: max(s.rsi_length + 1, s.streak_length + 2, s.rank_length + 2),
)
class ConnorsRsi(Indicator):
    """Connors RSI (TradingView): mean of RSI(close, rsi_length), RSI(up/down streak, streak_length) and PercentRank(ROC(1), rank_length).

    Streak = consecutive closes up (+n) or down (-n), 0 on an unchanged close. PercentRank is
    100 * (count of the previous ``rank_length`` 1-bar ROC values <= current) / rank_length.
    """

    def __init__(
        self, rsi_length: int = 3, streak_length: int = 2, rank_length: int = 100
    ) -> None:
        self.rsi_length = _check(rsi_length)
        self.streak_length = _check(streak_length)
        self.rank_length = _check(rank_length)
        self._rust = _tantra.RustConnorsRsi(rsi_length, streak_length, rank_length)

    def update(self, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close))
        return r
