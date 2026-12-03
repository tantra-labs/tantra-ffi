"""Runner deadline, missing-callback, error propagation and replay determinism."""

import time

import pytest
import tantra
from tantra import _tantra


def make_bars(n=3):
    iid = _tantra.InstrumentId("NSE", "RELIANCE")
    return [
        _tantra.Bar(
            iid,
            "100",
            "110",
            "90",
            str(100 + i),
            "1000",
            f"2026-11-05T09:{30 + i:02d}:00+00:00",
        )
        for i in range(n)
    ]


class Hanging:
    def on_bar(self, bar):
        time.sleep(0.2)


def test_timeout_aborts_hung_strategy():
    runner = _tantra.StrategyRunner(Hanging(), "algo")
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        runner.run_bars(make_bars(10), 0.3)
    assert time.monotonic() - start < 1.5


def test_missing_on_bar_raises_attribute_error():
    runner = _tantra.StrategyRunner(object(), "algo")
    with pytest.raises(AttributeError):
        runner.run_bars(make_bars(2))


def test_attribute_error_inside_on_bar_propagates():
    class Buggy:
        def on_bar(self, bar):
            raise AttributeError("inner bug")

    runner = _tantra.StrategyRunner(Buggy(), "algo")
    with pytest.raises(AttributeError, match="inner bug"):
        runner.run_bars(make_bars(2))


class BuyOnSecond(tantra.Strategy):
    def __init__(self):
        super().__init__()
        self.n = 0
        self.acks = []

    def on_bar(self, bar):
        self.n += 1
        if self.n == 2:
            self.buy("RELIANCE", 1)

    def on_order_event(self, event):
        super().on_order_event(event)
        self.acks.append(event)


def test_replay_is_deterministic_and_uses_bar_timestamp():
    bars = make_bars(3)
    stamps = []
    for _ in range(2):
        s = BuyOnSecond()
        result = tantra.run(s, bars)
        assert result.orders_filled == 1
        assert len(s.acks) == 1
        stamps.append(s.acks[0].timestamp)
    assert stamps[0] == stamps[1]
    assert stamps[0].startswith("2026-11-05T09:31:00")


def test_bars_processed_equals_len():
    bars = make_bars(5)
    assert tantra.run(tantra.Strategy(), bars).bars_processed == len(bars)
