"""Gap 0015: a flat position is positive zero ("0"), never "-0"."""

from __future__ import annotations

from decimal import Decimal

from tantra import _tantra
from tantra.instrument import InstrumentId
from tantra.paper import PaperSession

RELIANCE = InstrumentId("RELIANCE", "NSE")


def _bar(price: str, ts: str) -> _tantra.Bar:
    return _tantra.Bar(RELIANCE.to_compiled(), price, price, price, price, "1000", ts)


def test_flat_position_after_round_trip_is_positive_zero():
    session = PaperSession(cash=Decimal(1_000_000))
    session.set_market_price(RELIANCE, Decimal(100))
    session.place_order(
        RELIANCE,
        "BUY",
        Decimal(10),
        order_type="LIMIT",
        limit_price=Decimal(100),
        ts_iso="2023-11-14T22:13:20Z",
    )
    session.feed_bar(_bar("100", "2023-11-14T22:13:21Z"))
    session.place_order(RELIANCE, "SELL", Decimal(10), ts_iso="2023-11-14T22:13:22Z")
    session.feed_bar(_bar("100", "2023-11-14T22:13:23Z"))
    assert len(session.fills()) == 2
    positions = session.positions()
    assert positions, "flat entry is kept by the engine"
    for value in positions.values():
        assert value == 0
        assert str(value) == "0"
        assert not value.is_signed()
