"""Replay the Rust-generated risk golden vectors through the native facade."""

import json
from pathlib import Path
from typing import Any

import pytest
from tantra import _tantra
from tantra.risk import RiskEngine, RiskRefusedError, check_order

TS = "2026-11-05T09:30:00+05:30"
GOLDEN = json.loads((Path(__file__).parent / "golden" / "risk_golden.json").read_text())


def _apply(engine: Any, step: dict[str, str]) -> None:
    op = step["op"]
    if op == "register_algo":
        engine.register_algo(step["algo_id"])
    elif op == "halt_global":
        engine.halt_global("golden", TS)
    elif op == "set_reduce_only":
        engine.set_reduce_only()
    elif op == "price_band":
        engine.set_price_band(
            _tantra.InstrumentId.from_str(step["symbol"]),
            step["lower"],
            step["upper"],
            step["reference"],
        )
    else:
        raise AssertionError(f"unknown setup op {op}")


@pytest.mark.parametrize("case", GOLDEN, ids=[c["name"] for c in GOLDEN])
def test_native_matches_golden(case: dict[str, Any]) -> None:
    engine = RiskEngine()
    for step in case["setup"]:
        _apply(engine, step)
    o = case["order"]
    order = _tantra.OrderRequest(
        _tantra.InstrumentId.from_str(o["symbol"]),
        _tantra.OrderSide(o["side"]),
        "LIMIT",
        o["quantity"],
        o["algo_id"],
        limit_price=o["limit_price"],
    )
    if case["approved"]:
        check_order(engine, order, TS)
        return
    with pytest.raises(RiskRefusedError) as excinfo:
        check_order(engine, order, TS)
    assert excinfo.value.rule == case["rule"]
