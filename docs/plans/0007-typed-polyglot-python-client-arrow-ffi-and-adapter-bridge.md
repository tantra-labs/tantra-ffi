# 0007 — Full Typed Python `/api/v2` SDK (`Client` & `AsyncClient`), Zero-Copy Arrow PyCapsule FFI, and Rust-Backed Broker Bridge

**Status**: Proposed (2026-12-30)  
**Master Plan**: root [`0037`](../../../docs/plans/0037-systematic-categorized-api-architecture.md)  
**Target Scope**: `tantra-ffi` (`crates/tantra-ffi-codegen`, `crates/tantra-ffi-py`, `python/tantra/client/`, `python/tantra/adapters/`)

---

## 0. Executive Summary & Objective

Upgrade `tantra-ffi` (L4 Python FFI Bridge) across Category `C12` so Python strategies, notebooks, CLI scripts, and `tantra-adapters` enjoy 100% typed parity with Rust: expand `tantra.client.Client` from 15 methods to the full 12-category OpenAPI v2 surface (adding `AsyncClient` + WS `/stream` and `/acp` clients), replace JSON-string PyO3 functions in `_tantra` with typed `Decimal` classes and Arrow C-Stream `PyCapsule` `Decimal128(38, 8)` zero-copy readers, and expose risk-gated Rust `tantra-exec`/`tantra-market` broker handles to `tantra.adapters`.

---

## 1. Context & Gaps Covered

| Gap | Summary |
|---|---|
| [`0018`](../gaps/0018-complete-generated-python-client-async-and-stream-api.md) | Expand `tantra.client.Client` from 15 to full `C1`–`C11` typed OpenAPI v2 methods, add `AsyncClient` + `stream()`/`acp()`, and switch `API_VERSION` to `"v2"` |
| [`0019`](../gaps/0019-typed-pyo3-domain-bindings-arrow-pycapsule-and-rust-broker-ffi.md) | Replace stringly-typed JSON `_tantra` functions with typed `Decimal` PyO3 objects, add zero-copy Arrow `PyCapsule` `Decimal128(38, 8)` bar/tick/chain readers on `InprocRuntime`, and expose risk-gated Rust L2 broker/feed handles for `tantra.adapters` |

---

## 2. Component Specifications & Phases

### Phase 1 — Generated Typed `Client`, `AsyncClient` & Streaming (`0018`)
1. Once `tantra-runtime` gap `0079` eliminates `AnyValue` in `openapi.v2.json`, extend `scripts/gen_client_models.py` to generate `Decimal`-preserving frozen dataclasses and typed operation methods across all 12 categories (`instruments`, `quotes`, `depth`, `bars`, `options_*`, `orders` + `modify`/`smart`/`basket`/`split`, `gtt`, `super_orders`, `margins`, `fees_estimate`, `funds`, `positions`, `holdings`, `trades`, `portfolios`, `screener`, `studies`, `strategies`, `backtests`, `sweeps`, `kill_switch`, `alerts`, `dossiers`).
2. Add `AsyncClient` (`asyncio` HTTP/WS + `py.detach` in-process dispatch) and typed `stream()` / `acp()` iterators; export `API_VERSION = "v2"`.

### Phase 2 — Typed PyO3 Domain Bindings, Arrow `PyCapsule` & Rust Broker FFI (`0019`)
1. Provide typed `Decimal` PyO3 wrappers alongside/replacing JSON-string functions (`estimate_fees`, `calculate_position_size`, `bs_greeks`, `plan_trade_json`, `analyze_chart_patterns_json` in `python/tantra/_tantra.pyi:328-360`), and expose `ModifyRequest`, `OrderVariety`, `GttOrderSpec`, `SuperOrderSpec`, `MarginBreakdown`, and `Provenance`.
2. Add `InprocRuntime.bars_arrow(...)`, `ticks_arrow(...)`, and `option_chain_arrow(...)` returning Arrow C-Stream `PyCapsule`s (`Decimal128(38, 8)`, zero JSON serialization, GIL released via `py.detach`).
3. Expose `RustBrokerAdapter` in `_tantra` wrapping `tantra-exec` (`RiskGatedExecutor` + `ResilientRouter` + `AuditSink`) and `tantra-market` feeds for Dhan, Zerodha, AngelOne, Upstox, and Paper so `tantra.adapters` (`tantra-adapters` plan `0006`) delegates directly to Rust instead of duplicating HTTP/WS logic in Python.

### Verification
- `python3 scripts/gen_client_models.py --check`, `cargo check --workspace --profile prod`, `maturin develop --profile prod`, `ruff check .`, `mypy --strict`, `pytest -q`.
