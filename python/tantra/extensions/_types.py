"""Shared validation helpers and the `Instrument` value object (no floats)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from tantra.extensions._errors import ExtensionError

EXCHANGES = ("NSE", "BSE", "NFO", "MCX", "CDS")
_DEC_RE = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")
_INT_RE = re.compile(r"^-?[0-9]+$")
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
I64_MIN = -(2**63)
I64_MAX = 2**63 - 1


def check_text(
    what: str, value: object, lo: int, hi: int, exc: type[ExtensionError]
) -> str:
    """Return `value` if it is a str whose length is within `lo..=hi`."""
    if not isinstance(value, str):
        raise exc(f"{what} must be str, got {type(value).__name__}")
    if not lo <= len(value) <= hi:
        raise exc(f"{what} length must be {lo}..={hi}, got {len(value)}")
    return value


def opt_text(
    what: str, value: object, hi: int, exc: type[ExtensionError]
) -> str | None:
    """Validate an optional text field (`None` passes)."""
    if value is None:
        return None
    return check_text(what, value, 0, hi, exc)


def to_decimal(what: str, value: object, exc: type[ExtensionError]) -> Decimal:
    """Accept `Decimal` or `int` only; reject `float`, `bool`, `str`."""
    if isinstance(value, (bool, float)):
        raise exc(f"{what}: {type(value).__name__} is not allowed, use Decimal")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise exc(f"{what}: non-finite decimal")
        return value
    raise exc(f"{what} must be Decimal, got {type(value).__name__}")


def dec_str(value: Decimal) -> str:
    """Canonical wire string for a finite Decimal (no exponent)."""
    return format(value, "f")


def parse_decimal_str(what: str, value: object, exc: type[ExtensionError]) -> Decimal:
    """Parse a decimal wire string (`^-?[0-9]+(\\.[0-9]+)?$`)."""
    if not isinstance(value, str) or not _DEC_RE.fullmatch(value):
        raise exc(f"{what} must be a decimal string, got {value!r}")
    try:
        return Decimal(value)
    except InvalidOperation as e:  # pragma: no cover - regex guards this
        raise exc(f"{what}: invalid decimal {value!r}") from e


def to_int(what: str, value: object, exc: type[ExtensionError]) -> int:
    """Accept a real `int` only (no bool, no float)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise exc(f"{what} must be int, got {type(value).__name__}")
    if not I64_MIN <= value <= I64_MAX:
        raise exc(f"{what} out of i64 range")
    return value


def parse_date(what: str, value: object, exc: type[ExtensionError]) -> date:
    """Parse `YYYY-MM-DD` (or pass a `date`; `datetime` is rejected)."""
    if isinstance(value, datetime):
        raise exc(f"{what} must be a date, not datetime")
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not _DATE_RE.fullmatch(value):
        raise exc(f"{what} must be YYYY-MM-DD, got {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise exc(f"{what}: invalid date {value!r}") from e


def is_int_str(value: str) -> bool:
    """True if `value` is a decimal integer string within i64."""
    return bool(_INT_RE.fullmatch(value)) and I64_MIN <= int(value) <= I64_MAX


def is_dec_str(value: str) -> bool:
    """True if `value` matches the decimal wire pattern."""
    return bool(_DEC_RE.fullmatch(value))


def ts_wire(what: str, value: object, exc: type[ExtensionError]) -> str:
    """RFC3339 UTC string for a tz-aware datetime; naive is rejected."""
    if not isinstance(value, datetime):
        raise exc(f"{what} must be datetime, got {type(value).__name__}")
    if value.tzinfo is None or value.utcoffset() is None:
        raise exc(f"{what} must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class Instrument:
    """Canonical instrument id (`{"exchange","symbol"[,"token","isin"]}`)."""

    exchange: str
    symbol: str
    token: str | None = None
    isin: str | None = None

    def __post_init__(self) -> None:
        if self.exchange not in EXCHANGES:
            raise ExtensionError(f"unknown exchange {self.exchange!r}")
        sym = check_text("symbol", self.symbol, 1, 64, ExtensionError).strip().upper()
        if not sym:
            raise ExtensionError("symbol must not be blank")
        object.__setattr__(self, "symbol", sym)
        opt_text("token", self.token, 64, ExtensionError)
        opt_text("isin", self.isin, 32, ExtensionError)

    @classmethod
    def parse(cls, text: str) -> Instrument:
        """Parse `EXCHANGE:SYMBOL`."""
        if not isinstance(text, str) or text.count(":") != 1:
            raise ExtensionError(f"instrument must be EXCHANGE:SYMBOL, got {text!r}")
        ex, sym = text.split(":")
        return cls(ex, sym)

    def __str__(self) -> str:
        return f"{self.exchange}:{self.symbol}"

    def to_wire(self) -> dict[str, Any]:
        """Core `InstrumentId` JSON shape."""
        out: dict[str, Any] = {"exchange": self.exchange, "symbol": self.symbol}
        if self.token is not None:
            out["token"] = self.token
        if self.isin is not None:
            out["isin"] = self.isin
        return out

    @classmethod
    def from_wire(cls, data: object) -> Instrument:
        """Build from `EXCHANGE:SYMBOL` or an `InstrumentId` object."""
        if isinstance(data, str):
            return cls.parse(data)
        if isinstance(data, dict):
            extra = set(data) - {"exchange", "symbol", "token", "isin"}
            if extra:
                raise ExtensionError(f"unknown instrument fields {sorted(extra)}")
            return cls(
                data.get("exchange", ""),
                data.get("symbol", ""),
                data.get("token"),
                data.get("isin"),
            )
        raise ExtensionError("instrument must be a string or object")
