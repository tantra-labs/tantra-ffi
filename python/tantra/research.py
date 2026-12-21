"""Typed wrappers over the native research bindings (plan 0006 / gap 0012)."""

from __future__ import annotations

import datetime
import json
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final, TypeAlias

from tantra import _tantra

__all__ = [
    "FEE_SCHEDULE_ID",
    "calculate_position_size",
    "cashflow_schedule_dates",
    "cashflow_total_contributed",
    "estimate_fees",
    "estimate_round_trip_fees",
    "evaluate_concentration",
    "evaluate_options_suitability",
    "multi_period_cashflow_optimize",
    "validate_research_dossier",
    "xirr",
]

FEE_SCHEDULE_ID: Final[str] = _tantra.FEE_SCHEDULE_ID

_Amount: TypeAlias = Decimal | str | int
_Json: TypeAlias = Mapping[str, Any] | str


def _default(obj: object) -> str:
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"not JSON serialisable: {type(obj).__name__}")


def _dump(value: _Json) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, default=_default)


def _load(text: str) -> dict[str, Any]:
    out: dict[str, Any] = json.loads(text, parse_float=Decimal)
    return out


def _date(d: str | datetime.date) -> str:
    return d if isinstance(d, str) else d.isoformat()


def xirr(
    flows: Sequence[tuple[str | datetime.date, _Amount]],
    terminal: tuple[str | datetime.date, _Amount],
    currency: str = "INR",
) -> Decimal:
    """Annualised ACT/365 internal rate of return (investor view)."""
    out: Decimal = _tantra.xirr(
        [(_date(d), a) for d, a in flows], (_date(terminal[0]), terminal[1]), currency
    )
    return out


def estimate_fees(request: _Json, schedule: str = FEE_SCHEDULE_ID) -> dict[str, Any]:
    return _load(_tantra.estimate_fees(_dump(request), schedule))


def estimate_round_trip_fees(
    request: _Json, exit_price: _Amount, schedule: str = FEE_SCHEDULE_ID
) -> dict[str, Any]:
    return _load(_tantra.estimate_round_trip_fees(_dump(request), exit_price, schedule))


def calculate_position_size(request: _Json) -> dict[str, Any]:
    return _load(_tantra.calculate_position_size(_dump(request)))


def evaluate_options_suitability(
    input: _Json,
    limits: _Json | None = None,
) -> dict[str, Any]:
    lim = None if limits is None else _dump(limits)
    return _load(_tantra.evaluate_options_suitability(_dump(input), lim))


def evaluate_concentration(
    input: _Json,
    limits: _Json | None = None,
) -> dict[str, Any]:
    lim = None if limits is None else _dump(limits)
    return _load(_tantra.evaluate_concentration(_dump(input), lim))


def validate_research_dossier(dossier: _Json) -> dict[str, Any]:
    return _load(_tantra.validate_research_dossier(_dump(dossier)))


def cashflow_schedule_dates(schedule: _Json) -> list[datetime.date]:
    return [
        datetime.date.fromisoformat(s)
        for s in _tantra.cashflow_schedule_dates(_dump(schedule))
    ]


def cashflow_total_contributed(schedule: _Json) -> Decimal:
    out: Decimal = _tantra.cashflow_total_contributed(_dump(schedule))
    return out


def multi_period_cashflow_optimize(
    request: _Json, schedule: str = FEE_SCHEDULE_ID
) -> dict[str, Any]:
    """Run the discrete SIP multi-period cash-flow optimizer (``CashFlowMpoPlan``)."""
    return _load(_tantra.multi_period_cashflow_optimize(_dump(request), schedule))
