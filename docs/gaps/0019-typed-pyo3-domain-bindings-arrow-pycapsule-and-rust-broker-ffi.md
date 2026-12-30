# Gap 0019 — Stringly-typed JSON `_tantra` functions, JSON-serialized `InprocRuntime` bar reads, and missing Rust L2 broker FFI bridge

- **Status**: open (2026-12-30)
- **Plan**: [`0007`](../plans/0007-typed-polyglot-python-client-arrow-ffi-and-adapter-bridge.md) (root [`0037`](../../../docs/plans/0037-systematic-categorized-api-architecture.md), root gap [`0036`](../../../docs/gaps/0036-split-rust-python-broker-stacks-and-asymmetric-coverage.md))
- **Scope**: `crates/tantra-ffi-py/src/`, `crates/tantra-ffi-codegen`, `python/tantra/adapters/`

## What's stubbed or hardcoded

1. **Stringly-Typed JSON FFI Functions**: `python/tantra/_tantra.pyi:328-360` exposes core quant/risk/pricing primitives as raw JSON/string functions (`estimate_fees(request_json: str) -> str`, `calculate_position_size(request_json: str) -> str`, `bs_greeks(...) -> tuple[str, ...]`, `plan_trade_json(...) -> str`, `analyze_chart_patterns_json(...) -> str`) and omits `ModifyRequest`, `OrderVariety`, `GttOrderSpec`, `SuperOrderSpec`, `MarginBreakdown`, and `Provenance`.
2. **No Zero-Copy Arrow `PyCapsule` Path on `InprocRuntime` / Lakehouse**: Fetching bars, ticks, or option chains via `Client.inproc` serializes `Decimal` columns to UTF-8 JSON bytes and reparses them in Python instead of streaming Arrow `Decimal128(38, 8)` `RecordBatch`es via `PyCapsule` (`__arrow_c_stream__`).
3. **No PyO3 Bridge Over Rust `tantra-exec` / `tantra-market`**: `python/tantra/adapters/` defines `MarketDataAdapter` and `ExecutionAdapter` protocols (which lack GTT, Super Order, smart order, multi-leg options, position conversion, and kill switch), while concrete brokers in `tantra-adapters` re-implement HTTP/WS in Python instead of binding to Rust's risk-gated `tantra-exec` and `tantra-market` crates.

## Why

JSON strings were used as a rapid FFI marshalling shortcut during Phases D–H, and `tantra.adapters` was authored before `tantra-exec-dhan` and unified L2 broker parity (`tantra-exec` plan `0006`) were planned.

## How to close it

1. Add typed `Decimal` PyO3 classes/methods for fees, position sizing, Black-76/BS Greeks, trade planning, and extended order/margin/provenance VOs (preserving `_json` aliases until callers migrate) with `py.detach` around batch work.
2. Expose zero-copy `__arrow_c_stream__` `PyCapsule` `Decimal128(38, 8)` readers for Lakehouse bars, ticks, and option chains on `InprocRuntime`.
3. Extend `tantra.adapters` protocols for `C1`/`C4`–`C8` capabilities and expose `RustBrokerClient` in `_tantra` backed by `RiskGatedExecutor` + `tantra-exec-audit` + `tantra-market` (`maturin develop --profile prod && pytest -q`).
