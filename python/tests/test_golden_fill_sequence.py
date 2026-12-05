"""Golden fill-sequence parity vs the Rust ledger.

The fixture is mirrored from tantra-ledger/crates/tantra-ledger/tests/fixtures/
(root gap 0014 step 6). Rust is the reference; divergences are strict xfails
tracked by tantra-ffi gap 0014.
"""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from tantra.instrument import InstrumentId
from tantra.money import Currency
from tantra.position import Position, PositionSide

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "golden_fill_sequence.json").read_text()
)

_AVG_QUANTIZE = "stand-in: Python Position quantizes avg_price to 0.01; Rust is exact"
_FLAT_AVG = "stand-in: Python Position zeroes avg_price when flat; Rust keeps last entry"
XFAIL = {
    "same_side_add_non_terminating_avg": _AVG_QUANTIZE,
    "full_close_long": _FLAT_AVG,
    "short_cover_partial_then_full": _FLAT_AVG,
}


def _param(case: dict) -> object:
    reason = XFAIL.get(case["name"])
    marks = (
        [
            pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason=f"{reason} — tantra-ffi/docs/gaps/0014-python-position-wheel-binding.md",
            )
        ]
        if reason
        else []
    )
    return pytest.param(case, id=case["name"], marks=marks)


@pytest.mark.parametrize("case", [_param(c) for c in CASES])
def test_golden_fill_sequence(case: dict) -> None:
    pos = Position(instrument_id=InstrumentId("RELIANCE"), currency=Currency.INR)
    per_fill: list[Decimal] = []
    for f in case["fills"]:
        before = pos.realized_pnl.to_major()
        pos.apply_fill(PositionSide[{"BUY": "LONG", "SELL": "SHORT"}[f["side"]]], f["qty"], f["price"])
        per_fill.append(pos.realized_pnl.to_major() - before)
    e = case["expected"]
    assert pos.side.name == e["side"]
    assert pos.quantity == Decimal(e["quantity"])
    assert pos.avg_price == Decimal(e["avg_price"])
    assert pos.realized_pnl.to_major() == Decimal(e["realized_pnl"])
    assert per_fill == [Decimal(x) for x in e["per_fill_realized"]]
