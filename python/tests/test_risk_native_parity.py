"""Replay the Rust-generated risk golden vectors through the native facade."""

import json
from pathlib import Path
from typing import Any

import pytest
from tantra import _tantra
from tantra.risk import RiskEngine, RiskLimits, RiskRefusedError, check_order

TS = "2026-11-05T09:30:00+05:30"
GOLDEN = json.loads((Path(__file__).parent / "golden" / "risk_golden.json").read_text())


def _apply(engine: Any, step: dict[str, str]) -> None:
    op = step["op"]
    if op == "register_algo":
        engine.register_algo(step["algo_id"], "golden", TS)
    elif op == "halt_global":
        engine.halt_global("golden", TS)
    elif op == "set_reduce_only":
        engine.set_reduce_only("golden", TS)
    elif op == "price_band":
        engine.set_price_band(
            _tantra.InstrumentId.from_str(step["symbol"]),
            step["lower"],
            step["upper"],
            step["reference"],
        )
    else:
        raise AssertionError(f"unknown setup op {op}")


def _order(base: dict[str, Any], quantity: str) -> Any:
    return _tantra.OrderRequest(
        _tantra.InstrumentId.from_str(base["symbol"]),
        _tantra.OrderSide(base["side"]),
        "LIMIT",
        quantity,
        base["algo_id"],
        limit_price=base["limit_price"],
    )


def _expect(engine: Any, order: Any, ts: str, expected: dict[str, Any]) -> None:
    if expected["approved"]:
        check_order(engine, order, ts)
        return
    with pytest.raises(RiskRefusedError) as excinfo:
        check_order(engine, order, ts)
    assert excinfo.value.rule == expected["rule"]


@pytest.mark.parametrize("case", GOLDEN, ids=[c["name"] for c in GOLDEN])
def test_native_matches_golden(case: dict[str, Any]) -> None:
    limits = case.get("limits")
    engine = (
        RiskEngine(RiskLimits.from_dict(limits)) if limits is not None else RiskEngine()
    )
    for step in case["setup"]:
        _apply(engine, step)
    o = case["order"]
    if "orders" in case:
        for sent, expected in zip(case["orders"], case["results"], strict=True):
            _expect(engine, _order(o, sent["quantity"]), expected["ts"], expected)
        return
    _expect(engine, _order(o, o["quantity"]), TS, case)
