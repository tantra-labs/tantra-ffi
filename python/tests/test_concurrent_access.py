"""Concurrent multi-threaded access to frozen PyO3 classes (gap 0010).

Verifies that ``PaperExchange``, ``RiskEngine``, and ``StrategyRunner`` can be
shared across Python threads without raising ``RuntimeError: Already borrowed``
when ``py.detach`` releases the GIL or when callbacks re-enter the object.
"""

from __future__ import annotations

import threading
from decimal import Decimal

import tantra._tantra as _t


def test_paper_exchange_shared_across_threads() -> None:
    """Two threads concurrently step and read a single PaperExchange."""
    ex = _t.PaperExchange(Decimal(1_000_000), seed=7)
    inst = _t.InstrumentId("NSE", "RELIANCE")
    ex.set_market_price(inst, Decimal(100))

    errors: list[Exception] = []
    barrier = threading.Barrier(2)

    def driver(idx: int) -> None:
        try:
            barrier.wait(timeout=10)
            for i in range(100):
                ts = f"2026-01-02T09:{15 + (i % 45):02d}:00Z"
                order = _t.OrderRequest(
                    inst,
                    _t.OrderSide("BUY"),
                    "LIMIT",
                    Decimal(1),
                    "algo-1",
                    limit_price=Decimal(100),
                )
                oid = ex.place_order(order, ts)
                ex.advance_to(ts)
                if idx == 0 and i % 10 == 0:
                    ex.cancel_order(oid, ts)
                _ = ex.positions()
                _ = ex.cash()
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=driver, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)

    assert not any(t.is_alive() for t in threads), "worker thread deadlocked"
    assert not errors, f"concurrent PaperExchange errors: {errors}"


def test_risk_engine_halt_from_watchdog_thread() -> None:
    """A watchdog thread can trip halt_global while a worker checks orders."""
    engine = _t.RiskEngine()
    engine.register_algo("algo-1", "op", "2026-01-02T09:15:00Z")
    inst = _t.InstrumentId("NSE", "RELIANCE")
    engine.set_price_band(inst, Decimal(90), Decimal(110), Decimal(100))
    order = _t.OrderRequest(
        inst,
        _t.OrderSide("BUY"),
        "LIMIT",
        Decimal(1),
        "algo-1",
        limit_price=Decimal(100),
    )

    errors: list[Exception] = []
    halted_seen = threading.Event()

    def checker() -> None:
        try:
            for _ in range(200):
                try:
                    engine.check_order(order, "2026-01-02T09:16:00Z")
                except _t.RiskRefused:
                    halted_seen.set()
                    return
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    def watchdog() -> None:
        try:
            engine.halt_global("watchdog trip", "2026-01-02T09:16:00Z")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    t_check = threading.Thread(target=checker)
    t_dog = threading.Thread(target=watchdog)
    t_check.start()
    t_dog.start()
    t_check.join(timeout=30)
    t_dog.join(timeout=30)

    assert not errors, f"concurrent RiskEngine errors: {errors}"
    assert engine.is_halted()
    assert halted_seen.is_set() or engine.is_halted()


def test_strategy_runner_reentrant_callback() -> None:
    """on_bar and on_order_event can re-enter StrategyRunner without Already borrowed."""
    inst = _t.InstrumentId("NSE", "RELIANCE")
    runner_box: list[_t.StrategyRunner] = []

    class ReentrantStrategy:
        def on_bar(self, bar: _t.Bar) -> None:
            runner = runner_box[0]
            order = _t.OrderRequest(
                inst,
                _t.OrderSide("BUY"),
                "MARKET",
                Decimal(1),
                "algo-1",
            )
            runner.submit_order(order, "2026-01-02T09:15:00Z", fill_price=bar.close)

        def on_order_event(self, ack: _t.OrderAck) -> None:
            runner = runner_box[0]
            assert not runner.is_halted()
            runner.halt_global("reentrant halt", "2026-01-02T09:15:01Z")

    runner = _t.StrategyRunner(ReentrantStrategy(), "algo-1")
    runner_box.append(runner)
    runner.register_algo("algo-1")
    runner.set_price_band(inst, Decimal(90), Decimal(110), Decimal(100))

    bar = _t.Bar(
        inst,
        Decimal(100),
        Decimal(101),
        Decimal(99),
        Decimal(100),
        Decimal(10),
        "2026-01-02T09:15:00Z",
    )
    summary = runner.run_bars([bar])
    assert summary.processed == 1
    assert runner.is_halted()
