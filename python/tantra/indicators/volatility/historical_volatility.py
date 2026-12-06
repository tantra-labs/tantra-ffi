# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Historical volatility (volatility family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._india import TRADING_DAYS_PER_YEAR
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("historical_volatility", "volatility", warmup=lambda s: s.length + 1)
class HistoricalVolatility(Indicator):
    """Annualised historical volatility in percent: 100 * stdev(ln(close/prev), length) * sqrt(periods_per_year).

    Population stdev of log returns. ``periods_per_year`` defaults to 252 NSE/BSE trading days
    (pass bars per year for intraday data). Delegated to the Rust twin (root gap 0016;
    two-pass stdev, ln parity tolerance 1e-12). A non-positive price yields a 0.0 log return."""

    def __init__(
        self,
        length: int = 10,
        periods_per_year: Decimal = Decimal(TRADING_DAYS_PER_YEAR),
    ) -> None:
        self.length = _check(length)
        periods_per_year = to_decimal(periods_per_year)
        if periods_per_year <= 0:
            raise ValueError("periods_per_year must be > 0")
        self.periods_per_year = periods_per_year
        self._rust = _tantra.RustHistoricalVolatility(length, periods_per_year)

    def update(self, close: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(close))
        return r
