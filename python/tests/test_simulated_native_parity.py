"""Parity gate for ``NextOpenExecution(backend='native')`` vs ``PaperExchange`` (root 0021)."""

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.backtest.l2_sim import L2Execution
from tantra.backtest.simulated import NextOpenExecution, SessionOpen, resolve_backend
from tantra.bar import Bar
from tantra.execution import Fill
from tantra.instrument import InstrumentId
from tantra.money import Currency, Money
from tantra.order import OrderIntent


def test_resolve_backend_accepts_native() -> None:
    assert resolve_backend("native") == "native"
    assert resolve_backend("python") == "python"
    assert resolve_backend("auto") == "python"


def test_next_open_native_matches_paper_exchange_and_l2_native() -> None:
    cash = Money(Decimal(1_000_000), Currency.INR)
    sim = NextOpenExecution(cash=cash, backend="native")
    l2 = L2Execution(cash=cash, backend="native")
    ex = _tantra.PaperExchange(cash.amount)

    assert sim.backend == "native"
    assert l2.backend == "native"

    iid = InstrumentId("RELIANCE", "NSE")
    ts1 = 1_700_000_000_000_000_000
    ts2 = ts1 + 60_000_000_000
    bar1 = Bar(iid, ts1, Decimal(100), Decimal(105), Decimal(99), Decimal(102), Decimal(1000))
    bar2 = Bar(iid, ts2, Decimal(102), Decimal(106), Decimal(101), Decimal(104), Decimal(1200))

    c_bar1 = _tantra.Bar(
        iid.to_compiled(), bar1.open, bar1.high, bar1.low, bar1.close, bar1.volume, "2023-11-14T22:13:20Z"
    )
    c_bar2 = _tantra.Bar(
        iid.to_compiled(), bar2.open, bar2.high, bar2.low, bar2.close, bar2.volume, "2023-11-14T22:14:20Z"
    )

    sim.on_event(SessionOpen(ts1, [bar1]), ts1)
    l2._impl._exchange.feed_bar(c_bar1)
    ex.feed_bar(c_bar1)

    intent = OrderIntent.market_buy(iid, Decimal(10))
    sim.submit("ord-1", intent, ts1)
    l2.submit("ord-1", intent, ts1)
    ex.place_order(
        _tantra.OrderRequest(
            iid.to_compiled(),
            _tantra.OrderSide("BUY"),
            "MARKET",
            Decimal(10),
            "paper",
        ),
        "2023-11-14T22:13:20Z",
    )

    sim.on_event(SessionOpen(ts2, [bar2]), ts2)
    l2._impl._exchange.feed_bar(c_bar2)
    l2._impl.advance_to(ts2)
    ex.feed_bar(c_bar2)
    ex.advance_to("2023-11-14T22:14:20Z")

    sim_fills = [e for e in sim.drain_events() if isinstance(e, Fill)]
    l2_fills = [e for e in l2.drain_events() if isinstance(e, Fill)]
    ex_fills = ex.fills()

    assert len(sim_fills) == len(l2_fills) == len(ex_fills) == 1
    assert sim_fills[0].trade.price == l2_fills[0].trade.price == ex_fills[0].price
    assert sim_fills[0].trade.quantity == l2_fills[0].trade.quantity == ex_fills[0].quantity
    assert sim.cash == l2.cash == Money(ex.cash(), Currency.INR)
