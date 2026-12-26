"""Tests for the `tantra.risk` facade over the native Rust `RiskEngine`."""

import pytest
from tantra import _tantra
from tantra.risk import (
    OrderRejected,
    RiskEngine,
    RiskLimits,
    RiskRefusal,
    RiskRefusalRecord,
    RiskRefused,
    RiskRefusedError,
    check_order,
    limits_from_config,
)


def test_native_classes_reexported() -> None:
    assert RiskEngine is _tantra.RiskEngine
    assert RiskLimits is _tantra.RiskLimits
    assert RiskRefused is _tantra.RiskRefused
    assert RiskRefusedError is _tantra.RiskRefused


def test_refusal_dataclasses_constructible() -> None:
    refusal = RiskRefusal("code", "rule", {"k": "v"})
    assert refusal.code == "code"
    assert refusal.rule == "rule"
    assert refusal.context == {"k": "v"}
    refused = RiskRefusalRecord("order-1", 123, "code", "rule", {})
    assert refused.order_id == "order-1"
    assert refused.ts == 123
    rejected = OrderRejected("order-1", 123, "ErrorCode::RiskRefused")
    assert rejected.reason == "ErrorCode::RiskRefused"


def test_limits_from_config_passes_through_known_keys() -> None:
    limits = limits_from_config({"risk": {"max_notional": "5000"}})
    assert limits == _tantra.RiskLimits.from_dict({"max_notional": "5000"})
    assert limits != _tantra.RiskLimits()


def test_limits_from_config_refuses_unknown_keys() -> None:
    with pytest.raises(ValueError, match="unknown_key"):
        limits_from_config({"risk": {"unknown_key": 1}})


def test_limits_from_config_absent_table_is_default() -> None:
    assert limits_from_config({}) == _tantra.RiskLimits()


def test_limits_from_config_refuses_invalid_value() -> None:
    with pytest.raises(ValueError):
        limits_from_config({"risk": {"max_notional": "-1"}})


def test_limits_from_config_refuses_float() -> None:
    with pytest.raises(ValueError):
        limits_from_config({"risk": {"max_notional": 5000.5}})


def _order() -> "_tantra.OrderRequest":
    return _tantra.OrderRequest(
        _tantra.InstrumentId.from_str("NSE:RELIANCE"),
        _tantra.OrderSide("BUY"),
        "LIMIT",
        "10",
        "algo-1",
        limit_price="2450.00",
    )


def test_check_order_refuses_unregistered_algo() -> None:
    engine = RiskEngine()
    with pytest.raises(RiskRefusedError) as excinfo:
        check_order(engine, _order())
    assert excinfo.value.rule
    assert not engine.is_algo_registered("algo-1")


def test_check_order_passes_once_registered() -> None:
    engine = RiskEngine()
    engine.register_algo("algo-1", "desk", "2026-01-05T04:00:00Z")
    check_order(engine, _order())
