"""Pre-trade risk for Python (ADR 0018).

A thin face on the Rust risk gate: the authoritative engine is ``tantra-risk``
(SEBI algo ids, the order-to-trade ratio breaker, price bands, freeze limits,
kill switches). The compiled :class:`RiskEngine` ships in the wheel (gap
0003, narrowed); ``RiskLimits`` / ``TradingState`` / ``RiskStage`` /
``Command`` / ``RiskDecision`` remain unbound: every access raises
``RuntimeError`` from :func:`_native_attr` and the probing callers fall back to
the pure-Python rules below.

* :class:`RiskEngine`: the native gate. ``check_order(order, ts_iso=None)``
  raises :class:`RiskRefusedError` (machine-readable code on ``.rule``). One
  engine per process (root ADR 0008); the caller registers algos explicitly.
* :func:`check_order`: ``check_order(engine, order, now)``; never registers an
  algo on its own.
* :func:`limits_from_config`: reads ``[risk]`` from a run's parsed TOML table.
"""
# wheel surface (T13): pure-Python pre-trade checks (was tantra_examples._kernel.risk).

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import tantra
from tantra._tantra import RiskEngine
from tantra._tantra import RiskRefused as RiskRefusedError

if TYPE_CHECKING:
    Command: Any
    RiskDecision: Any
    RiskLimits: Any
    RiskStage: Any
    TradingState: Any

__all__ = [
    "Command",
    "OrderRejected",
    "RiskDecision",
    "RiskEngine",
    "RiskLimits",
    "RiskRefusal",
    "RiskRefused",
    "RiskRefusedError",
    "RiskStage",
    "TradingState",
    "check_order",
    "limits_from_config",
]

_NATIVE = frozenset(
    {
        "Command",
        "RiskDecision",
        "RiskLimits",
        "RiskStage",
        "TradingState",
    }
)

_POSITION_EPS = Decimal("1e-9")
"""Tolerance for the reduce-only rule (legacy float-sourced positions were exact
decimal in the Rust gate itself)."""


def _native_attr(name: str) -> Any:
    """Wheel native-surface attribute by name (ex 0006 closure).

    The wheel ships only the version constants; every other name (the compiled
    risk-engine classes) does not exist there, so this raises ``RuntimeError``
    (never ``AttributeError``) and the probing callers fall back to the
    pure-Python path, exactly as they treated a missing kernel extension (gap
    0006-tantra-wheel-kernel-domain-surface).
    """
    if name == "SCHEMA_VERSION":
        return tantra.SCHEMA_VERSION
    if name == "API_VERSION":
        return tantra.API_VERSION
    if name == "RiskEngine":
        return RiskEngine
    raise RuntimeError(
        "the tantra wheel ships no compiled risk engine; see "
        "tantra-ffi/docs/plans/0002-tantra-wheel-domain-harness-surface.md"
    )


def __getattr__(name: str) -> Any:
    if name in _NATIVE:
        return _native_attr(name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def limits_from_config(config: Mapping[str, Any]) -> Any:
    """The :class:`RiskLimits` of a run's parsed TOML table.

    Reads the ``[risk]`` table (and ``[risk.order_rate]``) through
    :meth:`RiskLimits.from_dict`, the same parser the Rust config uses; an
    absent section means no limits. Raises ``ValueError`` for an unknown key
    or an invalid value.

    Return type is ``Any``: :class:`RiskLimits` only exists as a dynamic
    ``_native_attr`` proxy (gap 0006), not a statically importable name.
    """
    table = config.get("risk")
    return _native_attr("RiskLimits").from_dict({} if table is None else dict(table))


def check_order(engine: RiskEngine, order: Any, now: str | None = None) -> None:
    """Check one order against ``engine``.

    Raises :class:`RiskRefusedError` (rule code on ``.rule``) when the gate
    refuses. The caller owns the engine (one per process, root ADR 0008) and
    registers algos explicitly; this never registers one, and Python never
    falls back to float rules.
    """
    engine.check_order(order, now)


@dataclass(frozen=True, slots=True)
class RiskRefusal:
    """A refused order, in the audit-record shape the runner writes.

    The live refusal raised by the gate is ``RiskRefusalError``; this record is
    what the audit trail keeps.
    """

    code: str
    rule: str
    context: dict[str, Any] = field(default_factory=dict)


def check_state(
    side: Any, quantity: Decimal, position: Decimal, trading_state: Any
) -> RiskRefusal | None:
    """The trading-state rules: ``Halted`` refuses everything, ``Reducing`` refuses
    anything that would open the position further.

    ``position`` is the signed position plus the same-side working remainder.
    While ``Reducing`` an order passes only if ``position + sign * quantity``
    stays within ``[min(position, 0), max(position, 0)]`` (a flat position
    refuses everything). Quantities and positions are exact ``Decimal``;
    the small tolerance below absorbs legacy float-sourced positions during the
    transition, while the gate itself (``tantra-risk``) is exact decimal.
    """
    state = str(trading_state)
    if state == "halted":
        return RiskRefusal(
            "risk_trading_halted", "trading_halted", {"rule": "trading_halted"}
        )
    if state != "reducing":
        return None
    sign = (
        Decimal(1)
        if str(getattr(side, "value", side)).upper() == "BUY"
        else Decimal(-1)
    )
    qty = Decimal(str(quantity))
    pos = Decimal(str(position))
    after = pos + sign * qty
    if (
        abs(pos) > _POSITION_EPS
        and after >= min(pos, Decimal(0)) - _POSITION_EPS
        and after <= max(pos, Decimal(0)) + _POSITION_EPS
    ):
        return None
    return RiskRefusal(
        "risk_reduce_only_violation",
        "reduce_only",
        {
            "rule": "reduce_only",
            "position": pos,
            "side": getattr(side, "value", side),
            "quantity": qty,
        },
    )


@dataclass(frozen=True, slots=True)
class RiskRefused:
    """Audit record: the risk gate refused ``order_id`` at ``ts`` (ns). Always followed by
    the :class:`OrderRejected` for the same order (``AuditKind::RiskRefused``)."""

    order_id: str
    ts: int
    code: str
    rule: str
    context: dict[str, Any]


@dataclass(frozen=True, slots=True)
class OrderRejected:
    """Audit record: ``order_id`` was refused before submit; ``reason`` is the ``ErrorCode``
    wire spelling (``AuditKind::OrderRejected``)."""

    order_id: str
    ts: int
    reason: str
