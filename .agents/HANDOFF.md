# HANDOFF — `tantra-ffi` (L4)

**Status** (2027-01-01): `main`; Python client models regenerated from `tantra-runtime/.../schema/openapi.v2.json` (latest `b93d239`, `GET /api/v2/session`; `scripts/gen_client_models.py --check` gates drift). `domain_schema.json` synced to `tantra-core` `SCHEMA_VERSION` 32.

## Phase / Slice Status
- **Open: gap 0017** (`docs/gaps/`): unified `tantra.time` naive-datetime guard and `Option<&str>` `ts_iso` in `PaperExchange` (low severity, R4 item from retired plan 0005).
- Done 2027-01-01: gap 0018 partially closed (generated per-tag sync/async namespaces for 130 ops, `AsyncClient`, generic `stream()`/`acp()`; typed frames wait on runtime gap 0081).
- Done 2027-01-01: gap 0020 partially closed (`tantra.extensions` `@tantra.extension` SDK + `python -m tantra.worker` NDJSON stdio host; protocol in the `worker.py` docstring and the gap doc); `domain_schema.json` synced to core v32.
- Done (git history): root plan 0027 Steps 22-24 (single `TantraError` base, strict decimals, `Decimal128(38,8)` Arrow round-trip; frozen pyclasses with `parking_lot::Mutex` and `gil_used = false`; stubs checked against native; `RiskEngine` replaced the retired `check_state`/`TradingState`; native `NextOpenExecution` parity); paper exchange wheel embedding (`PaperSession`, golden tape `python/tests/golden/paper_golden.json`, GTD); `tantra.{portfolio,risk,calendar,options,metrics}` wheel lift; indicator families (74 kinds); `tantra.backtest.session`, `tantra.screener`, `tantra.ai`, `tantra.adapters`; trade-plan bindings.

## Decisions & Discoveries
- pyo3 0.30: `Python::attach`/`detach` replace `with_gil`/`allow_threads`; extension modules use `abi3-py310`; pyo3 0.22 is incompatible with rustc 1.95.
- Arrow zero-copy via `FFI_ArrowArrayStream` + `PyCapsule`.
- `PYO3_PYTHON` is not pinned (`.cargo/config.toml` only documents it); set it in your shell when needed, CI exports it. Venv at `.venv`; rebuild with `maturin develop` after Rust signature changes or Python tests run against a stale `.so`.
- `paper_golden.json` is the single canonical vector, byte-identical across the paper engine, WASM and this wheel (`test_paper_golden_identity.py`).
- Compiled top-level `Bar`/`OrderSide`/`OrderStatus` coexist with the pure-Python `tantra.bar`/`order` modules (documented split).
- `.pyi` stubs are generated (`make codegen`); never hand-edit. Venv ruff FURB157 hits on untouched files are pre-existing.

## Immediate Next Step
- Runtime gap 0083 consumes `python -m tantra.worker` (ResearchWorker); then close gap 0017; run `make all` (fmt, clippy, cargo test, codegen, wheel, pytest) before tagging.

## Operating Invariants
- Profile `prod`; `cargo check --workspace --profile prod`, `maturin develop --profile prod`, `pytest -q`.
- Zero floats across the FFI boundary (`Decimal` <-> `decimal.Decimal`); GIL released (`py.detach`) for Rust batch work.
- Tests only in `tests/` (CI grep guard forbids `#[cfg(test)]` in `src/`).
