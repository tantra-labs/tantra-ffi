# wheel surface (T13): Black-Scholes pricing + option-chain models (was tantra_examples._kernel.{option,greeks}).

"""Option domain models (ADR 0014).

Option contracts, chains, styles and kinds for derivative pricing and execution.

Decimal-canonical (ex 0006): every price, strike, implied volatility and size is an
exact ``decimal.Decimal``; ``InstrumentId`` is the wheel's ``tantra.instrument`` type.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Any

from tantra.instrument import InstrumentId
from tantra.types import to_decimal

__all__ = [
    "Greeks",
    "OptionChain",
    "OptionContract",
    "OptionKind",
    "OptionStyle",
    "bs_greeks",
    "bs_price",
    "implied_volatility",
]

# Financial fields that must be finite and non-negative Decimals.
_FINANCIAL_FIELDS = ("strike", "bid", "ask", "mid", "iv", "open_interest", "volume")


class OptionKind(Enum):
    """Call or Put option."""

    CALL = "call"
    PUT = "put"


class OptionStyle(Enum):
    """Exercise style: European or American."""

    EUROPEAN = "european"
    AMERICAN = "american"


@dataclass(frozen=True, slots=True)
class OptionContract:
    """A single option contract."""

    instrument_id: InstrumentId
    expiry: dt.date
    strike: Decimal
    kind: OptionKind
    style: OptionStyle = OptionStyle.EUROPEAN
    bid: Decimal = Decimal(0)
    ask: Decimal = Decimal(0)
    mid: Decimal = Decimal(0)
    iv: Decimal = Decimal(0)
    open_interest: Decimal = Decimal(0)
    volume: Decimal = Decimal(0)
    greeks: Any = None

    def __post_init__(self) -> None:
        for name in _FINANCIAL_FIELDS:
            value = to_decimal(getattr(self, name))
            if not value.is_finite() or value < 0:
                raise ValueError(f"{name} must be finite and >= 0, got {value}")
            object.__setattr__(self, name, value)


@dataclass(frozen=True, slots=True)
class OptionChain:
    """A snapshot of options across strikes and expiries for an underlying."""

    underlying: InstrumentId
    expiry: dt.date
    spot: Decimal
    contracts: list[OptionContract]

    def __post_init__(self) -> None:
        spot = to_decimal(self.spot)
        if not spot.is_finite() or spot < 0:
            raise ValueError(f"spot must be finite and >= 0, got {spot}")
        object.__setattr__(self, "spot", spot)


"""Black-Scholes / Black-76 pricing and Greeks, delegated to Rust.

Thin facade over ``tantra_market_finance::pricing`` (via ``tantra._tantra``). Every
value crosses the boundary as an exact ``decimal.Decimal`` string (zero-floats
policy); the Rust side computes internally in ``f64`` and rounds to 8 places.

Python unit conventions are applied here: theta per calendar day (Rust per year / 365),
vega per 1% vol (Rust per 1.0 / 100), rho per 1% rate (Rust per 1.0 / 100). Expired or
zero-vol inputs (``tau <= 0`` or ``iv <= 0``) return intrinsic value and degenerate
Greeks without calling Rust, which rejects non-positive parameters.

``model="bs"`` is Black-Scholes with continuous dividend yield ``q``; ``model="black76"``
treats ``spot`` as the forward and ignores ``q``.
"""

from tantra import _tantra

_ZERO = Decimal(0)


def _to_dec(value: Decimal | int | str) -> Decimal:
    """Coerce a numeric operand to an exact ``Decimal`` (wheel ``to_decimal`` semantics)."""
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _s(value: Decimal) -> str:
    return format(value, "f")


@dataclass(frozen=True, slots=True)
class Greeks:
    """Option Greeks and theoretical price."""

    price: Decimal
    delta: Decimal
    gamma: Decimal
    theta: Decimal
    vega: Decimal
    rho: Decimal

    def __getitem__(self, key: str) -> Decimal:
        return getattr(self, key)


def _intrinsic(kind: OptionKind, spot: Decimal, strike: Decimal) -> Decimal:
    if kind == OptionKind.CALL:
        return max(_ZERO, spot - strike)
    return max(_ZERO, strike - spot)


def bs_price(
    kind: OptionKind,
    spot: Decimal,
    strike: Decimal,
    tau: Decimal,
    iv: Decimal,
    r: Decimal = Decimal("0.07"),
    q: Decimal = Decimal(0),
    model: str = "bs",
) -> Decimal:
    """Theoretical price for a European option (Black-Scholes or Black-76)."""
    spot, strike, tau, iv, r, q = (_to_dec(v) for v in (spot, strike, tau, iv, r, q))
    if tau <= 0 or iv <= 0:
        return _intrinsic(kind, spot, strike)
    return Decimal(
        _tantra.bs_price(
            kind.value, _s(spot), _s(strike), _s(tau), _s(iv), _s(r), _s(q), model
        )
    )


def bs_greeks(
    kind: OptionKind,
    spot: Decimal,
    strike: Decimal,
    tau: Decimal,
    iv: Decimal,
    r: Decimal = Decimal("0.07"),
    q: Decimal = Decimal(0),
    model: str = "bs",
) -> Greeks:
    """Analytical Greeks (theta per day, vega and rho per 1%)."""
    spot, strike, tau, iv, r, q = (_to_dec(v) for v in (spot, strike, tau, iv, r, q))
    if tau <= 0 or iv <= 0:
        price = _intrinsic(kind, spot, strike)
        delta = Decimal(1) if (kind == OptionKind.CALL and spot >= strike) else _ZERO
        if kind == OptionKind.PUT:
            delta = Decimal(-1) if spot <= strike else _ZERO
        return Greeks(
            price=price, delta=delta, gamma=_ZERO, theta=_ZERO, vega=_ZERO, rho=_ZERO
        )
    price_s, delta_s, gamma_s, theta_s, vega_s, rho_s = _tantra.bs_greeks(
        kind.value, _s(spot), _s(strike), _s(tau), _s(iv), _s(r), _s(q), model
    )
    return Greeks(
        price=Decimal(price_s),
        delta=Decimal(delta_s),
        gamma=Decimal(gamma_s),
        theta=Decimal(theta_s) / Decimal(365),  # daily theta convention
        vega=Decimal(vega_s) / Decimal(100),  # per 1% vol convention
        rho=Decimal(rho_s) / Decimal(100),  # per 1% rate convention
    )


def implied_volatility(
    price: Decimal,
    spot: Decimal,
    strike: Decimal,
    tau: Decimal,
    r: Decimal = Decimal("0.07"),
    kind: OptionKind = OptionKind.CALL,
    tol: Decimal = Decimal("1e-5"),
    max_iter: int = 100,
    q: Decimal = Decimal(0),
    model: str = "bs",
) -> Decimal | None:
    """Implied volatility from the Rust solver; ``None`` if it does not converge.

    ``tol`` and ``max_iter`` are accepted for backward compatibility and ignored
    (the Rust solver owns its tolerances).
    """
    price, spot, strike, tau, r, q = (
        _to_dec(v) for v in (price, spot, strike, tau, r, q)
    )
    if tau <= 0 or price <= 0:
        return None
    result = _tantra.implied_volatility(
        _s(price), _s(spot), _s(strike), _s(tau), _s(r), _s(q), kind.value, model
    )
    return None if result is None else Decimal(result)
