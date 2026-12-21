"""Golden/parity tests for the native research bindings (plan 0006 / gap 0012 / gap 0016)."""

from __future__ import annotations

import datetime
import itertools
import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from tantra import _tantra, research

_ROOT = Path(__file__).resolve().parents[3]
INR = "Inr"


def money(v: str) -> dict[str, str]:
    return {"amount": v, "currency": INR}


def no_floats(obj: Any) -> None:
    assert not isinstance(obj, float)
    if isinstance(obj, dict):
        for v in obj.values():
            no_floats(v)
    elif isinstance(obj, list):
        for v in obj:
            no_floats(v)


FEE_REQ = {
    "instrument": {"exchange": "NSE", "symbol": "RELIANCE"},
    "instrument_kind": "equity",
    "side": "BUY",
    "price": "2500",
    "quantity": "10",
    "product": "delivery",
}


def test_xirr_golden() -> None:
    r = research.xirr([("2025-01-01", Decimal(10000))], ("2026-01-01", Decimal(11000)))
    assert isinstance(r, Decimal)
    assert abs(r - Decimal("0.1")) < Decimal("1e-9")


def test_xirr_no_sign_change() -> None:
    with pytest.raises(ValueError):
        research.xirr([("2025-01-01", Decimal(10000))], ("2026-01-01", "0"))


def test_xirr_accepts_dates() -> None:
    r = research.xirr(
        [(datetime.date(2025, 1, 1), 10000)],
        (datetime.date(2026, 1, 1), Decimal(11000)),
    )
    assert abs(r - Decimal("0.1")) < Decimal("1e-9")


def test_fees() -> None:
    one = research.estimate_fees(FEE_REQ)
    no_floats(one)
    rt = research.estimate_round_trip_fees(FEE_REQ, Decimal(2600))
    no_floats(rt)
    assert research.FEE_SCHEDULE_ID == "india-discount-2026-04"
    assert _tantra.FEE_SCHEDULE_ID == research.FEE_SCHEDULE_ID

    def total(b: dict[str, Any]) -> Decimal:
        return sum((Decimal(v["amount"]) for v in b.values()), Decimal(0))

    assert total(one) > 0
    assert total(rt) >= total(one)
    with pytest.raises(ValueError):
        research.estimate_fees(FEE_REQ, schedule="nope")


def sched(initial: str, periodic: str) -> dict[str, Any]:
    return {
        "initial_capital": money(initial),
        "periodic_amount": money(periodic),
        "cadence": {"kind": "monthly_ist_day", "day": 5},
        "installments": 24,
        "start_date_ist": "2026-01-05",
    }


def test_cashflow_schedule() -> None:
    s = sched("0", "10000")
    dates = research.cashflow_schedule_dates(s)
    assert len(dates) in (24, 25)
    assert all(isinstance(d, datetime.date) for d in dates)
    assert all(a < b for a, b in itertools.pairwise(dates))
    assert research.cashflow_total_contributed(s) == Decimal(240000)


def test_cashflow_lot_sip_golden() -> None:
    lot_sched = json.loads(
        (_ROOT / "tantra-core/tests/golden/cashflow_lot_sip.json").read_text()
    )
    dates = research.cashflow_schedule_dates(lot_sched)
    assert len(dates) == 12
    assert dates[0].isoformat() == "2026-12-05"
    assert all(a < b for a, b in itertools.pairwise(dates))
    with pytest.raises(ValueError):
        research.cashflow_total_contributed(lot_sched)


def test_multi_period_cashflow_optimize_golden() -> None:
    req_body = json.loads(
        (
            _ROOT
            / "tantra-ledger/crates/tantra-ledger/tests/golden/allocation_cashflow_mpo_request_v1.json"
        ).read_text()
    )
    req = {
        "schedule": {
            "initial_capital": money("50000"),
            "periodic_amount": money("10000"),
            "cadence": {"kind": "monthly_ist_day", "day": 5},
            "installments": 2,
            "start_date_ist": "2026-01-01",
        },
        **req_body,
    }
    out = research.multi_period_cashflow_optimize(req)
    no_floats(out)
    assert out["fee_schedule_id"] == research.FEE_SCHEDULE_ID
    assert Decimal(out["total_contributed"]["amount"]) == Decimal(70000)
    assert len(out["periods"]) == 3
    invested = Decimal(out["total_invested"]["amount"])
    fees = Decimal(out["total_fees"]["amount"])
    cash = Decimal(out["final_cash"]["amount"])
    assert invested + fees + cash == Decimal(70000)
    holdings = {
        h["instrument"]["symbol"]: Decimal(h["value"]) for h in out["final_holdings"]
    }
    assert holdings["CCC"] % Decimal(5) == 0

    with pytest.raises(ValueError):
        research.multi_period_cashflow_optimize(req, schedule="nope")

    bad_cov = deepcopy(req)
    bad_cov["steps"][0]["covariance"][0]["value"][1]["value"] = "0.02"
    with pytest.raises(ValueError, match="step 0"):
        research.multi_period_cashflow_optimize(bad_cov)

    unknown_field = dict(req, unexpected=True)
    with pytest.raises(_tantra.ConversionError):
        research.multi_period_cashflow_optimize(unknown_field)


def test_dossier_display_fields_golden() -> None:
    dossier = json.loads(
        (
            _ROOT
            / "tantra-core/crates/tantra-research/tests/golden/dossier_display_fields.json"
        ).read_text()
    )
    plan = json.loads(
        (
            _ROOT
            / "tantra-core/crates/tantra-research/schema/golden/trade_plan_long_signal_golden.json"
        ).read_text()
    )
    dossier["candidates"][0]["plan"] = plan
    out = research.validate_research_dossier(dossier)
    no_floats(out)
    assert len(out["portfolio_impact"]["instrument_weights_before"]) == 1
    assert len(out["portfolio_impact"]["instrument_weights_after"]) == 2
    assert out["candidates"][0]["validation"]["passed"] is True
    assert Decimal(out["candidates"][0]["marginal_risk_contribution"]) == Decimal(
        "0.031"
    )
    assert len(out["cash_flow"]["path"]) == 2
    assert Decimal(out["cash_flow"]["twrr"]) == Decimal("0.12")
    assert Decimal(out["cash_flow"]["benchmark_xirr"]) == Decimal("0.1")


def test_options_suitability() -> None:
    base = {
        "available_capital": money("100000"),
        "profile": "long_premium",
        "required_premium_or_margin": money("10000"),
        "premium_notional": money("10000"),
        "round_trip_fees": money("100"),
        "max_loss": money("10000"),
        "breakeven_move_pct": "1.2",
        "iv_expected_move_1sigma_pct": "1.5",
        "theta_per_day": money("50"),
    }
    out = research.evaluate_options_suitability(base)
    assert "verdict" in out
    no_floats(out)
    naked = dict(base, profile="undefined_risk_short", max_loss=None)
    refused = research.evaluate_options_suitability(naked)
    no_floats(refused)
    assert refused["verdict"]["verdict"] == "refused"
    assert refused["verdict"]["reasons"]


def _iid(sym: str) -> dict[str, str]:
    return {"exchange": "NSE", "symbol": sym}


def _conc_input(proposed_value: str) -> dict[str, Any]:
    return {
        "holdings": [
            {"instrument": _iid("INFY"), "value": money("22000")},
            {"instrument": _iid("TCS"), "value": money("26000")},
        ],
        "proposed": [{"instrument": _iid("TCS"), "delta_value": money(proposed_value)}],
        "classifications": [
            {"instrument": _iid("INFY"), "value": {"sector": None, "underlying": None}},
        ],
        "total_equity": money("100000"),
    }


def test_concentration_report_weights() -> None:
    rep = research.evaluate_concentration(_conc_input("4000"))
    no_floats(rep)
    (tcs,) = rep["instruments"]
    assert tcs["instrument"]["symbol"] == "TCS"
    assert Decimal(tcs["value"]["pre_weight"]) == Decimal("0.26")
    assert Decimal(tcs["value"]["post_weight"]) == Decimal("0.30")


def test_concentration_refusal_raises_risk_refused() -> None:
    limits = {"max_single_instrument_weight": "0.25"}
    with pytest.raises(_tantra.RiskRefused, match="rule="):
        research.evaluate_concentration(_conc_input("4000"), limits)


def test_invalid_json() -> None:
    err = _tantra.ConversionError
    with pytest.raises(err):
        research.estimate_fees("{bad")
    with pytest.raises(err):
        research.calculate_position_size("{bad")
    with pytest.raises(err):
        research.evaluate_options_suitability("{bad")
    with pytest.raises(err):
        research.evaluate_concentration("{bad")
    with pytest.raises(err):
        research.cashflow_schedule_dates("{bad")
    with pytest.raises(err):
        research.cashflow_total_contributed("{bad")
    with pytest.raises(err):
        research.multi_period_cashflow_optimize("{bad")
    with pytest.raises(err):
        research.validate_research_dossier("{}")
