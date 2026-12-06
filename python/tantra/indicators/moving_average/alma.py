# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Arnaud Legoux moving average."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.indicators._util import check as _check
from tantra.types import to_decimal


@indicator("alma", "moving_average", warmup=lambda s: s.period)
class Alma(Indicator):
    """ALMA: Gaussian-weighted MA, w_i = exp(-(i-m)^2 / (2 s^2)), m = floor(offset*(n-1)), s = n/sigma.

    i = 0 is the oldest bar in the window. Weights are normalised to sum to 1. Delegated to the Rust twin (root gap 0016; exp is
    computed in Rust ``Decimal``, parity tolerance 1e-12).
    """

    def __init__(
        self,
        period: int = 9,
        offset: Decimal = Decimal("0.85"),
        sigma: Decimal = Decimal(6),
    ) -> None:
        self.period = _check(period)
        offset, sigma = to_decimal(offset), to_decimal(sigma)
        if not Decimal(0) <= offset <= Decimal(1):
            raise ValueError(f"offset must be in [0, 1], got {offset}")
        if sigma <= 0:
            raise ValueError(f"sigma must be > 0, got {sigma}")
        self.offset, self.sigma = offset, sigma
        self._rust = _tantra.RustAlma(period, offset, sigma)

    def update(self, x: Decimal) -> Decimal | None:
        r: Decimal | None = self._rust.update(to_decimal(x))
        return r
