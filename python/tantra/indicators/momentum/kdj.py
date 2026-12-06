# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Stochastic KDJ (momentum family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator(
    "kdj",
    "momentum",
    inputs=("high", "low", "close"),
    outputs=("k", "d", "j"),
    warmup=lambda s: s.fastk + s.slowk + s.slowd - 2,
)
class Kdj(Indicator):
    """Stochastic KDJ: RSV over ``fastk`` bars, K = MA(RSV), D = MA(K), J = 3K - 2D.

    ``slowk_ma`` / ``slowd_ma`` choose the smoothing (see :func:`make_ma`; default SMA).
    RSV is 0 on a flat window (talib convention). ``update`` returns ``(k, d, j)``
    or ``None`` until warm.
    """

    def __init__(
        self,
        fastk: int = 9,
        slowk: int = 3,
        slowd: int = 3,
        slowk_ma: str = "sma",
        slowd_ma: str = "sma",
    ) -> None:
        self.fastk = _check(fastk)
        self.slowk = _check(slowk)
        self.slowd = _check(slowd)
        self._rust = _tantra.RustKdj(fastk, slowk, slowd, slowk_ma, slowd_ma)

    def update(
        self, high: Decimal, low: Decimal, close: Decimal
    ) -> tuple[Decimal, Decimal, Decimal] | None:
        r: tuple[Decimal, Decimal, Decimal] | None = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close)
        )
        return r
