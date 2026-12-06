# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Linear regression channel."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal


@dataclass(frozen=True, slots=True)
class LinearRegressionValue:
    value: Decimal
    slope: Decimal
    upper: Decimal
    lower: Decimal


@indicator(
    "linear_regression",
    "trend",
    outputs=("value", "slope", "upper", "lower"),
    warmup=lambda s: s.length,
)
class LinearRegression(Indicator):
    """Linear regression channel over ``length`` closes.

    value = end of the least-squares line, slope per bar, upper/lower = value +/- deviation *
    population std of the residuals. Delegated to the Rust twin (root gap 0016): the residual std
    is ``sqrt(sse / n)`` with ``sse`` summed from the fitted line (exact, no running-sum error
    on near-perfect fits); non-finite input is rejected at the boundary.
    """

    def __init__(
        self,
        length: int = 100,
        upper_deviation: Decimal = Decimal(2),
        lower_deviation: Decimal = Decimal(2),
    ) -> None:
        if length < 2:
            raise ValueError(f"length must be >= 2, got {length}")
        upper_deviation, lower_deviation = (
            to_decimal(upper_deviation),
            to_decimal(lower_deviation),
        )
        if upper_deviation < 0 or lower_deviation < 0:
            raise ValueError("deviations must be >= 0")
        self.length = length
        self.upper_deviation, self.lower_deviation = upper_deviation, lower_deviation
        self._rust = _tantra.RustLinearRegression(
            length, upper_deviation, lower_deviation
        )

    def update(self, x: Decimal) -> LinearRegressionValue | None:
        r: tuple[Decimal, Decimal, Decimal, Decimal] | None = self._rust.update(
            to_decimal(x)
        )
        return None if r is None else LinearRegressionValue(*r)
