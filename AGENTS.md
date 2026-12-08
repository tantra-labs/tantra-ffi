# tantra-ffi (L4 Soul)
PyO3 bridge and `tantra` wheel: exposes core types (`Price`, `Quantity`, `Bar`, `Tick`, `Order`, `Decision`) to Python; Arrow C-Stream `PyCapsule` zero-copy batches; `StrategyRunner`. Wheels: linux-x86_64 and linux-aarch64 via maturin.

## Invariants
- Decimals across the FFI boundary (`rust_decimal::Decimal` <-> `decimal.Decimal`), never floats.
- Release the GIL (`py.detach`) for Rust batch work; acquire it only for Python callbacks (`on_bar`, `on_tick`, `on_order_event`).
- `.pyi` stubs are generated from Rust types (`make codegen`); never hand-edit.
- Tests only in `tests/` (no inline `#[test]`, no `src/tests/`).

## Required skills & rules
- Skills: `simplify`, `code-review` (reviewer pass after non-trivial implementation).
- Rules (auto-load on matching files): build-discipline (`--profile prod`), testing-and-verification, architecture-and-coupling, interface-first-and-modularity, coding-and-ddd, scalability-and-concurrency, security-and-secrets; plus gap-tracking/handoff-hygiene when touching `docs/{gaps,plans}` or `.agents/HANDOFF.md`.

## Verify
`cargo check --workspace --profile prod`, `maturin develop --profile prod`, `pytest -q`.
