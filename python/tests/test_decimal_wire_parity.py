"""Golden parity tests for tantra-core decimal_wire.json across the FFI wheel (gap 0016)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from tantra import _tantra, research

_ROOT = Path(__file__).resolve().parents[3]
_DECIMAL_WIRE = _ROOT / "tantra-core" / "tests" / "golden" / "decimal_wire.json"


def _load_cases() -> list[dict[str, Any]]:
    data: dict[str, Any] = json.loads(_DECIMAL_WIRE.read_text())
    return list(data["cases"])


def _dossier_with_raw_theta(raw_amount_json: str) -> str:
    """Build a valid options_suitability ResearchDossier JSON injecting raw amount text."""
    base = {
        "dossier_id": "00000000-0000-4000-8000-0000000000a1",
        "use_case": "options_suitability",
        "question": "Decimal wire parity check",
        "summary": "Parity check summary",
        "receipt": {
            "receipt_id": "00000000-0000-4000-8000-0000000000b1",
            "as_of_ist": "2026-11-29T10:00:00+05:30",
            "fee_schedule_id": "india-discount-2026-04",
            "status": "verified",
            "data_ref_ids": ["ref-1"],
        },
        "options_check": {
            "available_capital": {"amount": "100000", "currency": "Inr"},
            "required_premium_or_margin": {"amount": "5000", "currency": "Inr"},
            "round_trip_fees": {"amount": "8", "currency": "Inr"},
            "fee_drag_bps": "16",
            "max_loss": {"amount": "5000", "currency": "Inr"},
            "max_loss_pct_of_capital": "5",
            "breakeven_move_pct": "1.1",
            "iv_expected_move_1sigma_pct": "3.2",
            "theta_per_day": {"amount": "__AMOUNT__", "currency": "Inr"},
            "verdict": {"verdict": "suitable"},
        },
    }
    return json.dumps(base).replace('"__AMOUNT__"', raw_amount_json, 1)


@pytest.mark.parametrize("case", _load_cases(), ids=lambda c: str(c["input"]))
def test_decimal_wire_parity_through_dossier(case: dict[str, Any]) -> None:
    payload = _dossier_with_raw_theta(case["input"])
    if case["accepted"]:
        raw_out = _tantra.validate_research_dossier(payload)
        parsed = json.loads(raw_out, parse_float=str)
        emitted = parsed["options_check"]["theta_per_day"]["amount"]
        assert emitted == case["canonical"]
        assert Decimal(emitted) == Decimal(case["canonical"])
        out_dict = research.validate_research_dossier(payload)
        assert out_dict["options_check"]["theta_per_day"]["amount"] == case["canonical"]
    else:
        with pytest.raises(_tantra.ConversionError):
            _tantra.validate_research_dossier(payload)


def test_decimal_wire_decision_and_value_objects() -> None:
    for case in _load_cases():
        raw = case["input"]
        canonical = case["canonical"]
        if not case["accepted"]:
            bad_decision = (
                '{"action":"place_order","symbol":"RELIANCE","side":"BUY",'
                f'"qty":"10","price_limit":{raw},"algo_id":"algo-1"}}'
            )
            with pytest.raises(_tantra.ConversionError):
                _tantra.Decision.from_json(bad_decision)
            continue

        val = Decimal(canonical)
        if val > 0:
            assert _tantra.Price(val).value == val
            assert _tantra.Quantity(val).value == val
            if raw.startswith('"'):
                good_decision = (
                    '{"action":"place_order","symbol":"RELIANCE","side":"BUY",'
                    f'"qty":"10","price_limit":{raw},"algo_id":"algo-1"}}'
                )
                dec = _tantra.Decision.from_json(good_decision)
                assert Decimal(dec.to_dict()["price_limit"]) == val
