# wheel surface (ex 0006): Decimal-canonical indicators registry (mirrors tantra_examples/_kernel/indicators public API)
# stand-in closure for tantra-examples gap 0006

"""Session pivot points (support_resistance family)."""
# mirror: kernel-verbatim port (gap 0006)

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tantra import _tantra
from tantra.indicators._base import Indicator, indicator
from tantra.types import to_decimal

MODES = ("standard", "fibonacci", "camarilla", "woodie")


@dataclass(frozen=True, slots=True)
class PivotPointsValue:
    pp: Decimal
    r1: Decimal
    r2: Decimal
    r3: Decimal
    s1: Decimal
    s2: Decimal
    s3: Decimal


@indicator(
    "pivot_points",
    "support_resistance",
    inputs=("high", "low", "close", "ts"),
    outputs=("pp", "r1", "r2", "r3", "s1", "s2", "s3"),
    warmup=None,
)
class PivotPoints(Indicator):
    """Pivot levels for the current IST session from the previous IST session's H/L/C.

    Sessions are detected with ``ist_session_day(ts)`` (daily bars: each bar is a session).
    First value is on the first bar of the second session; levels stay fixed all session.
    With P = previous (H+L+C)/3 and R = H-L:
    standard: R1=2P-L, S1=2P-H, R2/S2=P+/-R, R3=H+2(P-L), S3=L-2(H-P).
    fibonacci: R1..R3 = P + 0.382/0.618/1.0*R, S1..S3 = P - same.
    camarilla: R1..R3 = C + 1.1*R/12, /6, /4; S1..S3 = C - same (pp = P).
    woodie: P=(H+L+2C)/4 (no next-open available), other levels as standard.
    Delegated to the Rust twin (root gap 0016).
    """

    def __init__(self, mode: str = "standard") -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
        self.mode = mode
        self._rust = _tantra.RustPivotPoints(mode)
        self._raw: tuple[Decimal, ...] | None = None
        self._levels: PivotPointsValue | None = None

    @property
    def warmup(self) -> None:
        return None  # session-dependent: first value on the first bar of the second session

    def update(
        self, high: Decimal, low: Decimal, close: Decimal, ts: int
    ) -> PivotPointsValue | None:
        r = self._rust.update(
            to_decimal(high), to_decimal(low), to_decimal(close), int(ts)
        )
        if r is None:
            return None
        # levels are fixed within a session: keep returning the same object
        if r != self._raw:
            self._raw, self._levels = r, PivotPointsValue(*r)
        return self._levels
