# 0015 — `PaperSession.positions()` returns negative-zero Decimal after a flat round trip

**Status**: open

## What's stubbed or hardcoded

After a full buy-then-sell, `session.positions()` returns `Decimal('-0')` for the flat instrument, so `str()` gives `"-0"`. `tantra-examples/examples/basic/06_paper_trading.py` normalises it in the report builder (`Decimal(0) if v == 0 else v`) as a workaround (test `tests/unit/test_06_paper_trading.py`).

## Why

`-0` and `0` compare equal but stringify (and hash/serialise) differently, so golden JSON and idempotency hashes can disagree. Likely the same family as `tantra-core` gap 0010 (decimal wire scale); the root cause in the paper engine was not inspected.

## How to close it

Normalise a zero quantity to positive zero where the paper engine/ledger builds the position (or in the PyO3 Decimal conversion), add a regression test in `python/tests/`, then drop the example workaround.
