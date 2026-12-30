# Gap 0018 — `tantra.client.Client` wraps only 15 of 110 `/api/v2` paths with `Any` returns, lacks `AsyncClient`/`stream()`, and exports `API_VERSION = "v1"`

- **Status**: open (2026-12-30)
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
