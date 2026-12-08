# 0016 — No Python parity vector for core Decimal wire scale; cashflow optimizer unbound

**Status**: open (2026-12-08)
**Area**: `tantra-ffi` Python tests, `ffi-py` · **Severity**: low
**Related**: [0006](0006-python-fallback-parity-vectors.md), [0011](0011-decimal-extraction-strictness.md)

## What's stubbed or hardcoded

1. `tantra-core` `tests/golden/decimal_wire.json` (core gap 0010 remaining #1) pins canonical Decimal serialization, but no Python test consumes it, so wheel-side encode/decode can drift.
2. `multi_period_cashflow_optimize(request_json)` (`tantra-ledger` gap 0026 item 4) has no `ffi-py` binding. Not previously tracked in ffi gaps (0012 only notes it as blocked).

## How to close it

1. Add a pytest that loads the core golden file and asserts byte-for-byte round trip through the wheel's Decimal paths.
2. Once ledger 0026 ships the serde contract, add the `ffi-py` function (JSON in/out, typed errors) plus stub entry and a golden test.

## Verify

`maturin develop --profile prod`; `pytest -q`; `ruff check . && ruff format --check .`; `mypy --strict`.

## Dependencies

`tantra-core` 0010; `tantra-ledger` 0026.
