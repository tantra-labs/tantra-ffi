"""Golden-vector parity tests for remaining wheel domain modules (gap 0006)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from tantra import _tantra
from tantra._tantra import curve_metrics
from tantra.bar import Bar
from tantra.instrument import InstrumentId
from tantra.metrics import extract_metrics_from_bars
from tantra.money import Currency, Money
from tantra.order import OrderStatus
from tantra.order_state import IllegalStatusTransition, OrderEvent, OrderState
from tantra.portfolio import Account
from tantra.position import Position, PositionSide
from tantra.quant import mean, returns, solve_linear_system, std_dev
from tantra.sizing import fixed_quantity, fractional, risk_budget, whole_shares

GOLDEN = json.loads(
    (Path(__file__).parent / "golden" / "domain_golden.json").read_text(encoding="utf-8")
)


def test_sizing_matches_rust_golden() -> None:
    vec = GOLDEN["sizing"]
    raw = _tantra.calculate_position_size(json.dumps(vec["request"]))
    got = json.loads(raw)
    assert got == vec["expected"]

    # Pure-Python helpers must match exact Decimal sizing math.
    assert risk_budget(Decimal(100_000), Decimal("0.02"), Decimal(250), Decimal(240)) == Decimal(200)
    assert whole_shares(Decimal(100_000), Decimal("0.5"), Decimal(250)) == 200
    assert fractional(Decimal(100_000), Decimal("0.02"), Decimal(250)) == Decimal("8.00")
    assert fixed_quantity("15") == Decimal("15")


def test_portfolio_and_position_match_rust_golden() -> None:
    vec = GOLDEN["portfolio"]
    iid = InstrumentId("RELIANCE", "NSE")
    acct = Account("primary", Money.from_major(1_000_000, Currency.INR))
    pos = Position(instrument_id=iid, currency=Currency.INR)

    pos.apply_fill(PositionSide.LONG, Decimal(10), Decimal(100))
    d1 = pos.realized_pnl.amount
    pos.apply_fill(PositionSide.SHORT, Decimal(4), Decimal(120))
    d2 = pos.realized_pnl.amount - d1
    pos.apply_fill(PositionSide.SHORT, Decimal(10), Decimal(110))
    d3 = pos.realized_pnl.amount - d1 - d2
    acct.upsert_position(pos)

    assert [d1.normalize(), d2.normalize(), d3.normalize()] == [
        Decimal(x).normalize() for x in vec["realized_deltas"]
    ]
    stored = acct.get_position(iid)
    assert stored is not None
    assert stored.side.value == vec["final_side"]
    assert stored.quantity.normalize() == Decimal(vec["final_quantity"]).normalize()
    assert stored.avg_price.normalize() == Decimal(vec["final_avg_price"]).normalize()


def test_analytics_and_quant_match_rust_golden() -> None:
    vec = GOLDEN["analytics"]
    sharpe, mdd = curve_metrics(vec["curve"], vec["periods_per_year"])
    assert Decimal(sharpe).normalize() == Decimal(vec["sharpe"]).normalize()
    assert Decimal(mdd).normalize() == Decimal(vec["max_drawdown"]).normalize()

    prices = [Decimal(x) for x in vec["curve"]]
    rets = returns(prices)
    assert len(rets) == 3
    assert mean([Decimal(10), Decimal(20)]) == Decimal(15)
    assert std_dev([Decimal(10), Decimal(10)]) == Decimal(0)
    assert solve_linear_system([[Decimal(2), Decimal(0)], [Decimal(0), Decimal(4)]], [Decimal(6), Decimal(8)]) == [
        Decimal(3),
        Decimal(2),
    ]


def test_order_state_fsm_and_metrics_surface() -> None:
    st = OrderState()
    assert st.apply(OrderEvent.submitted(Decimal(10)))
    assert st.status is OrderStatus.SUBMITTED
    assert st.apply(OrderEvent.accepted())
    assert st.apply(OrderEvent.fill(Decimal(4), complete=False))
    assert st.status is OrderStatus.PARTIALLY_FILLED
    assert st.apply(OrderEvent.fill(Decimal(6), complete=True))
    assert st.status is OrderStatus.FILLED

    try:
        st.apply(OrderEvent.cancelled())
        raise AssertionError("cancelling a FILLED order should raise IllegalStatusTransition")
    except IllegalStatusTransition:
        pass

    iid = InstrumentId("RELIANCE", "NSE")
    bars = [
        Bar(iid, i * 86_400_000_000_000, Decimal(100), Decimal(102), Decimal(99), Decimal(101), Decimal(1000))
        for i in range(1, 22)
    ]
    m = extract_metrics_from_bars(["close", "sma20"], bars)
    assert m["close"] == Decimal(101)
    assert m["sma20"] == Decimal(101)
