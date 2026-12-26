"""Pre-trade risk for Python (ADR 0018).

A thin face on the Rust risk gate: the authoritative engine is ``tantra-risk``
(SEBI algo ids, the order-to-trade ratio breaker, price bands, freeze limits,
kill switches).

* :class:`RiskEngine`: the native gate. ``check_order(order, ts_iso=None)``
  raises :class:`RiskRefused` (machine-readable code on ``.rule``). One
  engine per process (root ADR 0008); the caller registers algos explicitly.
* :func:`check_order`: ``check_order(engine, order, now)``; never registers an
  algo on its own.
* :func:`limits_from_config`: reads ``[risk]`` from a run's parsed TOML table.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from tantra._tantra import RiskEngine, RiskLimits, RiskRefused

RiskRefusedError = RiskRefused
"""Alias of the native :class:`RiskRefused` exception (kept for compatibility)."""

__all__ = [
    "OrderRejected",
    "RiskEngine",
    "RiskLimits",
    "RiskRefusal",
    "RiskRefusalRecord",
    "RiskRefused",
    "RiskRefusedError",
    "check_order",
    "limits_from_config",
]


def limits_from_config(config: Mapping[str, Any]) -> RiskLimits:
    """The :class:`RiskLimits` of a run's parsed TOML table.

    Reads the ``[risk]`` table (and ``[risk.order_rate]``) through
    :meth:`RiskLimits.from_dict`, the same parser the Rust config uses; an
    absent section means no limits. Raises ``ValueError`` for an unknown key
    or an invalid value.
    """
    table = config.get("risk")
    return RiskLimits.from_dict({} if table is None else dict(table))


def check_order(engine: RiskEngine, order: Any, now: str | None = None) -> None:
    """Check one order against ``engine``.

    Raises :class:`RiskRefused` (rule code on ``.rule``) when the gate
    refuses. The caller owns the engine (one per process, root ADR 0008) and
    registers algos explicitly; this never registers one, and Python never
    falls back to float rules.
    """
    engine.check_order(order, now)


@dataclass(frozen=True, slots=True)
class RiskRefusal:
    """A refused order, in the audit-record shape the runner writes.

    The live refusal raised by the gate is ``RiskRefused``; this record is
    what the audit trail keeps.
    """

    code: str
    rule: str
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RiskRefusalRecord:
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
