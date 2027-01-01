# Gap 0018 — `tantra.client.Client` wraps only 15 of 110 `/api/v2` paths with `Any` returns, lacks `AsyncClient`/`stream()`, and exports `API_VERSION = "v1"`

- **Status**: partially closed (2027-01-01)
- **Plan**: [`0007`](../plans/0007-typed-polyglot-python-client-arrow-ffi-and-adapter-bridge.md) (root [`0037`](../../../docs/plans/0037-systematic-categorized-api-architecture.md))
- **Scope**: `python/tantra/client/`, `scripts/gen_client_models.py`, `crates/tantra-ffi-py`

## What's stubbed or hardcoded

1. **85% of `/api/v2` Missing on `tantra.client.Client`**: `python/tantra/client/__init__.py` exposes only 15 methods (`health`, `bars`, `screener_scans`, 3 `strategy_loop` helpers, 4 `backtest` helpers, 5 `portfolio` helpers, 3 `research_dossier` helpers), most returning `Any` (`line 255`). It has **zero** methods for `instruments`, `quotes`, `depth`, `universes`, `calendar`, `options/chain` & Greeks, `orders` (place/modify/cancel/cancel-all/smart/basket/split/events/fills), `gtt`, `orders/super`, `margins`, `fees/estimate`, `funds`, `positions` (close/convert), `holdings`, `trades`, `portfolios/{id}/{rebalance,capital-gains}`, `trading-state`, `kill-switch`, `approvals`, or `alerts`.
2. **No `AsyncClient` or WebSocket `/stream` & `/acp` Client**: Only synchronous request/response `Client` exists; Python callers cannot subscribe to `/api/v2/stream` or drive `/api/v2/acp` sessions through `tantra.client`.
3. **Legacy `API_VERSION = "v1"`**: `_tantra` still binds `tantra_core::API_VERSION` (`"v1"`) instead of `REST_API_VERSION` (`"v2"`).

## Why

`scripts/gen_client_models.py` could only generate typed dataclasses for the small subset of `openapi.v2.json` routes that did not emit `AnyValue` (`tantra-runtime` gap `0079`).

## How to close it

1. After `tantra-runtime` gap `0079` types all OpenAPI operations, extend `scripts/gen_client_models.py` to generate typed `Decimal`-safe models and grouped resource namespaces (`client.market`, `client.orders`, `client.gtt`, `client.margins`, `client.options`, `client.portfolios`, `client.studies`, `client.runs`, `client.risk`) while keeping existing top-level methods backward-compatible.
2. Add `AsyncClient` and `stream()` / `acp()` async iterators, switch `API_VERSION` to `"v2"`, and verify with `mypy --strict` + `pytest -q` against `Client.inproc`.

## Progress (2027-01-01)

- Item 3 (`API_VERSION` `"v2"`) was already done: `_tantra.API_VERSION` binds `tantra_core::REST_API_VERSION`.
- `scripts/gen_client_models.py` now also emits `python/tantra/client/_resources.py` (pinned to `OPENAPI_SHA256`, gated by `--check`): 30 per-tag namespaces with 130 typed operation methods (every non-websocket operation), each as a sync `<Tag>Api` and an `Async<Tag>Api`. `Client` and `AsyncClient` attach them (`client.orders.patch_orders_by_id(...)`, `client.funds.get_funds()`); tags colliding with hand-written `Client` methods get an `_api` suffix (`bars_api`, `portfolio_api`). Bodies reject floats; the 15 hand-written methods are unchanged.
- `tantra.client.AsyncClient` (`httpx`, extra `tantra[async]`) with `http`/`from_config`, `async with`/`aclose()`, and generic `stream()`/`acp()` WebSocket sessions (`websockets`; `dict[str, Any]` frames, `Decimal` floats, bearer header, 4 MiB frame cap).
- Tests: `python/tests/test_client_resources.py`, `test_client_async.py`.

## Still open

- Typed stream frames/commands once runtime gap `0081` publishes their schemas (and the `mode=paper|live|readonly`, new-channel and `modify_order` protocol changes).
- Regenerate as runtime gap `0080` W4-W7 routes land.
