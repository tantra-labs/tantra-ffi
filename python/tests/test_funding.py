"""Cash-flow and portfolio-baseline hooks (tantra-ffi gap 0013)."""

from __future__ import annotations

import datetime
import json
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tantra.backtest.simulated import NextOpenExecution
from tantra.base import Strategy
from tantra.context import LedgerContext
from tantra.funding import CashFlow, PortfolioBaseline, cashflows_from_schedule
from tantra.instrument import InstrumentId
from tantra.money import Currency, Money
from tantra.research import cashflow_total_contributed

INR = Currency.INR


def schedule(initial: int, periodic: int, n: int) -> dict[str, object]:
    return {
        "initial_capital": {"amount": str(initial), "currency": "Inr"},
        "periodic_amount": {"amount": str(periodic), "currency": "Inr"},
        "cadence": {"kind": "monthly_ist_day", "day": 5},
        "installments": n,
        "start_date_ist": "2026-01-05",
    }


def test_cashflow_validation() -> None:
    d = datetime.date(2026, 1, 5)
    assert CashFlow(d, Money.from_major(1, INR), 1).installment == 1
    with pytest.raises(ValueError):
        CashFlow(d, Money.zero(INR), 1)
    with pytest.raises(ValueError):
        CashFlow(d, Money.from_major(-1, INR), 1)


def test_schedule_example_and_str_input() -> None:
    s = schedule(5000, 10000, 3)
    flows = cashflows_from_schedule(s)
    assert [f.date for f in flows] == [datetime.date(2026, m, 5) for m in (1, 2, 3)]
    assert [f.installment for f in flows] == [1, 2, 3]
    assert flows[0].amount.amount == Decimal(15000)
    assert cashflows_from_schedule(json.dumps(s)) == flows


@given(
    initial=st.integers(0, 100_000),
    periodic=st.integers(1, 50_000),
    n=st.integers(1, 36),
)
def test_schedule_total_parity(initial: int, periodic: int, n: int) -> None:
    s = schedule(initial, periodic, n)
    flows = cashflows_from_schedule(s)
    total = sum((f.amount.amount for f in flows), Decimal(0))
    assert total == cashflow_total_contributed(s)
    assert len(flows) == n


def test_portfolio_baseline_math() -> None:
    a, b, c = (InstrumentId(s, "NSE") for s in ("AAA", "BBB", "CCC"))
    base = PortfolioBaseline(
        holdings_value={
            a: Money.from_major(100, INR),
            b: Money.from_major(50, INR),
            c: Money.from_major(25, INR),
        },
        sectors={a: "IT", b: "IT"},
        sector_caps={"IT": Decimal("0.3")},
        default_sector_cap=Decimal("0.2"),
    )
    assert base.total_value().amount == Decimal(175)
    assert base.sector_of(a) == "IT" and base.sector_of(c) is None
    values = base.sector_values()
    assert values["IT"].amount == Decimal(150)
    assert values["UNCLASSIFIED"].amount == Decimal(25)
    assert base.cap_for("IT") == Decimal("0.3")
    assert base.cap_for("BANK") == Decimal("0.2")
    assert PortfolioBaseline().cap_for("IT") is None
    assert PortfolioBaseline().total_value().amount == 0


def test_ledger_context_deposit() -> None:
    ctx = LedgerContext(cash=100)
    ctx.deposit(Money.from_major(50, INR))
    assert ctx.cash().amount == Decimal(150)
    with pytest.raises(ValueError):
        ctx.deposit(Money.zero(INR))
    with pytest.raises(ValueError):
        ctx.deposit(Money.from_major(-1, INR))
    other = next(c for c in Currency if c is not INR)
    with pytest.raises(ValueError):
        ctx.deposit(Money.from_major(1, other))


def test_portfolio_baseline_hook() -> None:
    ctx = LedgerContext()
    assert ctx.portfolio_baseline() is None
    base = PortfolioBaseline()
    ctx.set_portfolio_baseline(base)
    assert ctx.portfolio_baseline() is base
    ctx.set_portfolio_baseline(None)
    assert ctx.portfolio_baseline() is None


def test_next_open_execution_deposit_cash() -> None:
    port = NextOpenExecution(cash=Money.from_major(0, INR))
    port.deposit_cash(Money.from_major(250, INR))
    assert port.cash.amount == Decimal(250)
    assert port.available_cash.amount == Decimal(250)
    with pytest.raises(ValueError):
        port.deposit_cash(Money.zero(INR))


def test_strategy_default_on_cashflow_is_noop() -> None:
    class S(Strategy):
        name = "x"

    flow = CashFlow(datetime.date(2026, 1, 5), Money.from_major(1, INR), 1)
    assert S().on_cashflow(flow) is None


def test_schedule_currency_must_match() -> None:
    schedule = {
        "initial_capital": {"amount": "1000", "currency": "Usd"},
        "periodic_amount": {"amount": "1000", "currency": "Usd"},
        "cadence": {"kind": "monthly_ist_day", "day": 5},
        "installments": 2,
        "start_date_ist": "2026-01-05",
    }
    with pytest.raises(ValueError, match="USD"):
        cashflows_from_schedule(schedule)
