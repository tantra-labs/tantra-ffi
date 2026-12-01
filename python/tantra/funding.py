"""Cash-flow and portfolio-baseline value objects for runners (tantra-ffi gap 0013).

A ``CashFlow`` is a scheduled deposit (SIP instalment, initial capital) that a runner
credits to the execution port and context, then announces via ``Strategy.on_cashflow``.
A ``PortfolioBaseline`` describes holdings that exist outside the run (for example an
existing portfolio) plus sector caps, so a strategy can size against the whole book.
Money is exact ``Money``; caps are ``Decimal`` fractions. Pure: no I/O, no clock.
"""

from __future__ import annotations

import datetime
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from tantra.instrument import InstrumentId
from tantra.money import Currency, Money
from tantra.research import cashflow_schedule_dates

__all__ = ["CashFlow", "PortfolioBaseline", "cashflows_from_schedule"]

_UNCLASSIFIED = "UNCLASSIFIED"


@dataclass(frozen=True)
class CashFlow:
    """One deposit landing on ``date`` (``installment`` is 1-based)."""

    date: datetime.date
    amount: Money
    installment: int

    def __post_init__(self) -> None:
        if not self.amount.amount > 0:
            raise ValueError(f"cash flow amount must be > 0, got {self.amount}")


@dataclass(frozen=True)
class PortfolioBaseline:
    """Holdings outside the run, their sectors and sector caps (fractions of total)."""

    holdings_value: Mapping[InstrumentId, Money] = field(default_factory=dict)
    sectors: Mapping[InstrumentId, str] = field(default_factory=dict)
    sector_caps: Mapping[str, Decimal] = field(default_factory=dict)
    default_sector_cap: Decimal | None = None

    def total_value(self, currency: Currency = Currency.INR) -> Money:
        total = Money.zero(currency)
        for value in self.holdings_value.values():
            total = total + value
        return total

    def sector_of(self, iid: InstrumentId) -> str | None:
        return self.sectors.get(iid)

    def sector_values(self, currency: Currency = Currency.INR) -> dict[str, Money]:
        out: dict[str, Money] = {}
        for iid, value in self.holdings_value.items():
            sector = self.sectors.get(iid, _UNCLASSIFIED)
            out[sector] = out.get(sector, Money.zero(currency)) + value
        return out

    def cap_for(self, sector: str) -> Decimal | None:
        return self.sector_caps.get(sector, self.default_sector_cap)


def _money(spec: Mapping[str, Any], currency: Currency) -> Money:
    """``spec`` (wheel JSON ``{"amount", "currency"}``, e.g. ``"Inr"``) as ``currency`` Money."""
    declared = Currency(str(spec.get("currency", currency.value)).upper())
    if declared is not currency:
        raise ValueError(
            f"schedule amount is in {declared.value}, expected {currency.value}"
        )
    return Money.from_major(Decimal(str(spec["amount"])), currency)


def cashflows_from_schedule(
    schedule: Mapping[str, Any] | str, currency: Currency = Currency.INR
) -> list[CashFlow]:
    """Expand a cash-flow schedule into ordered ``CashFlow`` deposits.

    The first flow is initial capital plus the first instalment; the rest are periodic.
    """
    if isinstance(schedule, str):
        parsed: Mapping[str, Any] = json.loads(schedule, parse_float=Decimal)
    else:
        parsed = schedule
    dates = cashflow_schedule_dates(parsed)
    initial = _money(parsed["initial_capital"], currency)
    periodic = _money(parsed["periodic_amount"], currency)
    flows: list[CashFlow] = []
    for i, day in enumerate(dates, start=1):
        amount = initial + periodic if i == 1 else periodic
        if amount.amount > 0:
            flows.append(CashFlow(date=day, amount=amount, installment=i))
    return flows
