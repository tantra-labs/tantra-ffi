# 0014 — Python `Position` re-implements ledger math instead of binding Rust

**Status**: open

## What's stubbed or hardcoded
`python/tantra/position.py` carries its own averaging/PnL math. The golden fill-sequence
fixture (root gap 0014 step 6, `python/tests/fixtures/golden_fill_sequence.json`, mirrored
from `tantra-ledger`) shows divergence from the Rust `AccountState::apply_position_fill`:
- same-side add quantizes `avg_price` to 0.01 ROUND_HALF_UP (Python 100.29 vs Rust exact 100.28571428571428571428571429);
- fully closed position zeroes `avg_price` (Python 0 vs Rust keeps last entry price, e.g. 100 / 200).

Covered by strict xfails in `python/tests/test_golden_fill_sequence.py`.

## Why
The wheel has no binding for Rust `Portfolio` / `AccountState`.

## How to close it
Bind Rust `Portfolio`/`AccountState` through the wheel and delete the `python/tantra/position.py` math; the xfails then flip to passes (strict xfail forces removal of the marks).
