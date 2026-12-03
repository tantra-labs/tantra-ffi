"""High-level strategy authoring and backtesting for the Tantra SDK.

Pure-Python ``Strategy`` subclasses implement ``on_start`` / ``on_bar`` /
``on_tick`` / ``on_order_event`` and issue orders through ``self.buy`` /
``self.sell``. ``run()`` wires a strategy to the compiled ``StrategyRunner`` so
every order is validated by the SEBI pre-trade risk gate.

Note: the compiled ``StrategyRunner`` holds a PyO3 borrow on the strategy while
``run_bars``/``run_ticks`` execute, so runner methods cannot be invoked from
inside a callback. Orders issued inside ``on_bar`` are therefore buffered and
flushed by ``run()`` *after* the bars finish, when it is safe to submit.
"""
import bisect
import logging
from dataclasses import dataclass
from typing import Any, cast

from tantra import _tantra
from tantra import indicators as indicators_module
from tantra.types import instrument_id, to_decimal


@dataclass
class Parameter:
    """Declarative strategy hyper-parameter with bounds validation."""

    default: Any
    min: Any | None = None
    max: Any | None = None
    step: Any | None = None

    def __post_init__(self) -> None:
        if self.min is not None and self.default < self.min:
            raise ValueError(f"default {self.default} must be >= min {self.min}")
        if self.max is not None and self.default > self.max:
            raise ValueError(f"default {self.default} must be <= max {self.max}")

    @classmethod
    def int(cls, default, min=None, max=None) -> "Parameter":
        """Integer parameter helper (``step=1``)."""
        return cls(default, min=min, max=max, step=1)

    def as_dict(self) -> dict:
        return {
            "default": self.default,
            "min": self.min,
            "max": self.max,
            "step": self.step,
        }


def _build_order(symbol, side_code, quantity, limit_price, algo_id, tag):
    """Construct a canonical ``OrderRequest`` from SDK-level arguments."""
    order_type = "LIMIT" if limit_price is not None else "MARKET"
    quantity_str = str(to_decimal(quantity))
    limit = str(to_decimal(limit_price)) if limit_price is not None else None
    return _tantra.OrderRequest(
        instrument_id(symbol),
        _tantra.OrderSide(side_code),
        order_type,
        quantity_str,
        algo_id,
        limit_price=limit,
        tag=tag,
    )


class Strategy:
    """Base class for Tantra strategies.

    Subclasses override the lifecycle callbacks and issue orders with
    ``self.buy(...)`` / ``self.sell(...)``.
    """

    def __init__(self) -> None:
        self._runner: _tantra.StrategyRunner | None = None
        self._algo_id: str | None = None
        self.logger = logging.getLogger(self.__class__.__name__)
        self.indicators: Any = None  # set by run()
        self._in_callback = False
        self._pending_orders: list[_tantra.OrderRequest] = []
        # (bar, index of the first order buffered during that bar) — filled by
        # the compiled runner's ``on_bar_context`` hook so ``run()`` can stamp
        # each buffered order with its bar's timestamp and close.
        self._bar_marks: list[tuple[_tantra.Bar, int]] = []
        self._orders_filled = 0
        self._refusals = 0
        self._events = 0

    # -- lifecycle callbacks --------------------------------------------------
    def on_start(self) -> None:
        """Called once before bars are processed."""

    def on_bar(self, bar: _tantra.Bar) -> None:
        """Called for every bar in the backtest feed."""

    def on_tick(self, tick: _tantra.Tick) -> None:
        """Called for every tick in the feed."""

    def on_bar_context(self, bar: _tantra.Bar) -> None:
        """Runner hook: marks where this bar's buffered orders start (do not override)."""
        self._bar_marks.append((bar, len(self._pending_orders)))

    def on_order_event(self, event: Any) -> None:
        """Called for each order acknowledgement emitted by the runner."""
        self._events += 1

    # -- order entry ----------------------------------------------------------
    def buy(self, symbol: str, quantity, *, limit_price=None, tag=None):
        """Place a BUY order; returns an :class:`OrderAck` (or ``None`` while a
        backtest run is in progress -- acks arrive after ``run()`` returns)."""
        self._require_runner()
        order = _build_order(symbol, "BUY", quantity, limit_price, self._algo_id, tag)
        return self._submit(order)

    def sell(self, symbol: str, quantity, *, limit_price=None, tag=None):
        """Place a SELL order; returns an :class:`OrderAck` (or ``None`` while a
        backtest run is in progress -- acks arrive after ``run()`` returns)."""
        self._require_runner()
        order = _build_order(symbol, "SELL", quantity, limit_price, self._algo_id, tag)
        return self._submit(order)

    # -- internals ------------------------------------------------------------
    def _require_runner(self) -> None:
        if self._runner is None or self._algo_id is None:
            raise RuntimeError(
                "strategy is not attached to a runner; pass it to tantra.run(...)"
            )

    def _submit(self, order):
        if self._in_callback:
            # The driver (compiled runner or a session) owns the strategy while
            # callbacks execute: buffer the order and let it flush afterwards.
            self._pending_orders.append(order)
            return None
        if order.order_type == "MARKET":
            raise ValueError(
                "market orders need an explicit fill price; there is no "
                "reference price outside a bar callback (use limit_price)"
            )
        assert self._runner is not None
        try:
            ack = self._runner.submit_order(order, _tantra.now_iso())
        except _tantra.RiskRefused:
            self._refusals += 1
            raise
        self._orders_filled += 1
        return ack


@dataclass
class BacktestResult:
    """Summary of a single ``run()`` backtest."""

    bars_processed: int
    orders_filled: int
    events: int
    refusals: int
    algo_id: str

    def summary(self) -> str:
        return (
            f"Backtest(algo={self.algo_id}): bars={self.bars_processed} "
            f"orders_filled={self.orders_filled} events={self.events} "
            f"refusals={self.refusals}"
        )


def run(strategy: Strategy, bars, *, algo_id: str = "default-algo", on_start: bool = True,
        timeout_s: float | None = None) -> BacktestResult:
    """Run ``strategy`` over ``bars`` through the compiled ``StrategyRunner``."""
    strategy._algo_id = algo_id
    strategy._pending_orders = []
    strategy._bar_marks = []
    strategy._orders_filled = 0
    strategy._refusals = 0
    strategy._events = 0
    runner = _tantra.StrategyRunner(strategy, algo_id)
    strategy._runner = runner
    cast(Any, runner).register_algo(algo_id)
    strategy.indicators = indicators_module
    if on_start:
        strategy.on_start()
    try:
        strategy._in_callback = True
        summary = runner.run_bars(bars, timeout_s)
    finally:
        strategy._in_callback = False
    # Flush buffered orders now that the runner is no longer borrowed.
    bars_processed = summary.processed
    # Each order is stamped with the bar it was placed in: that bar's timestamp,
    # and its close as the fill price for market orders (deterministic replay).
    marks = strategy._bar_marks
    starts = [start for _, start in marks]
    for idx, order in enumerate(strategy._pending_orders):
        pos = bisect.bisect_right(starts, idx) - 1
        bar = marks[pos][0] if pos >= 0 else None
        if bar is None:
            raise ValueError("order was buffered outside a bar callback; place it from on_bar")
        fill_price = str(bar.close) if order.order_type == "MARKET" else None
        try:
            runner.submit_order(order, bar.timestamp, fill_price)
        except _tantra.RiskRefused:
            strategy._refusals += 1
            raise
        strategy._orders_filled += 1
    # Release the run's buffers (they hold every bar) once flushed.
    strategy._pending_orders = []
    strategy._bar_marks = []
    return BacktestResult(
        bars_processed=bars_processed,
        orders_filled=strategy._orders_filled,
        events=strategy._events,
        refusals=strategy._refusals,
        algo_id=algo_id,
    )
