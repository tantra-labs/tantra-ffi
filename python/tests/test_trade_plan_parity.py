"""Parity and lifecycle tests for ``tantra.trade_plan`` (plan 0004)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from tantra._tantra import ConversionError
from tantra.trade_plan import (
    TradeManager,
    analyze_chart_patterns,
    list_presets,
    plan_trade,
    preset_spec,
)

EXPECTED_PRESETS = ["atr_swing", "ee_plus", "pattern_breakout", "qullamaggie"]


def _instrument() -> dict[str, str]:
    return {"exchange": "NSE", "symbol": "RELIANCE"}


def _budget() -> dict[str, Any]:
    return {
        "equity": {"amount": "100000.00", "currency": "Inr"},
        "risk_pct": "0.01",
        "min_lot_size": "1",
    }


def _bar(
    *,
    open_px: str,
    high_px: str,
    low_px: str,
    close_px: str,
    ts: str = "2026-01-02T09:15:00Z",
    volume: str = "10000",
    interval: str = "1d",
) -> dict[str, Any]:
    return {
        "instrument": _instrument(),
        "interval": interval,
        "open": open_px,
        "high": high_px,
        "low": low_px,
        "close": close_px,
        "volume": volume,
        "timestamp": ts,
    }


def _sample_spec() -> dict[str, Any]:
    return preset_spec("atr_swing")


def _sample_inputs() -> dict[str, Any]:
    return {
        "subject": {"kind": "direct"},
        "instrument": _instrument(),
        "side": "BUY",
        "last_price": Decimal("1000.00"),
        "tick_size": Decimal("0.05"),
        "atr": Decimal("10.00"),
        "adr_pct": Decimal("3.00"),
        "swing_low": Decimal("980.00"),
        "ma_values": [],
        "timestamp": "2026-01-02T09:15:00Z",
    }


def test_presets_cover_all_four() -> None:
    presets = list_presets()
    assert presets == EXPECTED_PRESETS
    for name in presets:
        spec = preset_spec(name)
        assert spec["preset_id"] == name
        assert spec["version"] >= 1
    with pytest.raises(ValueError, match="unknown|MissingInput|preset"):
        preset_spec("nonexistent_preset")


def test_plan_trade_produces_exact_decimals() -> None:
    plan = plan_trade(_sample_spec(), _sample_inputs(), _budget())
    assert plan["spec_version"] == 1
    assert plan["side"] == "BUY"
    assert isinstance(Decimal(plan["entry"]), Decimal)
    assert isinstance(Decimal(plan["initial_stop"]), Decimal)
    assert isinstance(Decimal(plan["quantity"]), Decimal)
    assert Decimal(plan["quantity"]) > Decimal("0")
    assert len(plan["targets"]) >= 1


def test_trade_manager_lifecycle_and_roundtrip() -> None:
    plan = plan_trade(_sample_spec(), _sample_inputs(), _budget())
    mgr = TradeManager(plan)
    assert not mgr.is_closed()
    assert mgr.remaining_qty() == Decimal(plan["quantity"])
    assert mgr.current_stop() == Decimal(plan["initial_stop"])

    mgr.on_entry_fill(Decimal(plan["entry"]), Decimal(plan["quantity"]), "2026-01-02T09:15:00Z")

    # Holding bar that neither hits stop nor target.
    hold_bar = _bar(open_px="1000.00", high_px="1005.00", low_px="995.00", close_px="1002.00")
    actions = mgr.on_bar(hold_bar, {"atr": "10.00"})
    assert actions == []
    assert not mgr.is_closed()

    # Round-trip serialization preserves state.
    restored = TradeManager.from_json(mgr.to_json())
    assert restored.remaining_qty() == mgr.remaining_qty()
    assert restored.current_stop() == mgr.current_stop()
    assert restored.is_closed() == mgr.is_closed()

    # Session close with MA below close keeps trade open.
    close_actions = restored.on_session_close("1d", hold_bar, {"ma_value": "990.00"})
    assert isinstance(close_actions, list)
    assert not restored.is_closed()

    # Stop-out bar closes the trade.
    stop_bar = _bar(
        open_px="990.00",
        high_px="992.00",
        low_px="970.00",
        close_px="975.00",
        ts="2026-01-03T09:15:00Z",
    )
    exit_actions = restored.on_bar(stop_bar, {"atr": "10.00"})
    assert len(exit_actions) >= 1
    assert restored.is_closed()
    assert restored.remaining_qty() == Decimal("0")


def test_analyze_chart_patterns_runs_on_bars() -> None:
    bars = [
        _bar(
            open_px=str(100 + (i % 5)),
            high_px=str(105 + (i % 5)),
            low_px=str(98 + (i % 5)),
            close_px=str(102 + (i % 5)),
            ts=f"2026-01-{(i % 28) + 1:02d}T09:15:00Z",
        )
        for i in range(25)
    ]
    patterns = analyze_chart_patterns(bars, "1d")
    assert isinstance(patterns, list)


def test_rejects_floats_and_bools() -> None:
    bad_inputs = _sample_inputs()
    bad_inputs["last_price"] = 1000.0
    with pytest.raises(ConversionError):
        plan_trade(_sample_spec(), bad_inputs, _budget())

    plan = plan_trade(_sample_spec(), _sample_inputs(), _budget())
    mgr = TradeManager(plan)

    with pytest.raises(ConversionError):
        mgr.on_entry_fill(1000.0, Decimal("10"), "2026-01-02T09:15:00Z")  # type: ignore[arg-type]

    with pytest.raises(ConversionError):
        mgr.on_entry_fill(True, Decimal("10"), "2026-01-02T09:15:00Z")

    with pytest.raises(ConversionError):
        mgr.on_bar(
            _bar(open_px="1000.00", high_px="1005.00", low_px="995.00", close_px="1002.00"),
            {"atr": 10.0},
        )
