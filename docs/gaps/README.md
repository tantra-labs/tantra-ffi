# Gaps Index — `tantra-ffi`

Per workspace rule `.agents/rules/gap-tracking.md`:
- **Gaps** (`docs/gaps/XXXX-*.md`) are individual missing features, endpoints, or stubs.
- **Plans** (`docs/plans/XXXX-*.md`) are collections of gaps or multi-phase architectural features.
- When a gap is implemented and verified, remove the document from this
  directory and record it in the README "Closed" table below.

## Open Gaps

| # | Title | Scope | Status |
|---|-------|-------|--------|
| [0017](0017-time-helpers-and-paper-ts-option.md) | Unified `tantra.time` naive-datetime guard and `Option<&str>` `ts_iso` in `PaperExchange` | `tantra-ffi-py`, `python/tantra` | open (2026-12-26) |

## Closed Gaps

| # | Title | Closed In |
|---|-------|-----------|
| 0005 | Linux-only abi3 wheel, no release pipeline, no version sync | 2026-12-26 (root plan 0027 step 26): `pyproject.toml` `dynamic = ["version"]`, Linux/macOS/Windows OS classifiers, `pyarrow`/`pydantic` required dependencies, `auto-initialize` moved to `[dev-dependencies]` in `tantra-ffi-py`, and `.github/workflows/release.yml` added with `PyO3/maturin-action@v1` matrix (`manylinux_2_28` `x86_64`/`aarch64`, `macos` `universal2`, `windows` `x64`, `sdist`, `v*` PyPI trusted publishing + `__version__` smoke check) |
| 0003 | `tantra.risk` never reaches the compiled RiskEngine | 2026-12-26 (root plan 0027 step 24): migrated `tantra-examples/harness/runner.py` onto `RiskEngine`, retired unbound `TradingState`/`RiskStage`/`Command`/`RiskDecision`/`check_state`/`_native_attr`/`_POSITION_EPS` from `tantra.risk`, and updated `test_risk_surface.py` |
| 0006 | Pure-Python copies of Rust domain logic without parity vectors | 2026-12-26 (root plan 0027 step 24): added `freeze_limit_exceeded_refused` to `risk_golden.rs` / `risk_golden.json` and `domain_golden.rs` / `domain_golden.json` + `test_domain_parity.py` covering sizing, portfolio/position, analytics/quant, order_state, and metrics |
| 0010 | `#[pyclass]` borrow and re-entrancy under `py.detach` | 2026-12-26 (root plan 0027 step 23): `PaperExchange`, `RiskEngine`, `StrategyRunner`, and `InprocRuntime` are `frozen` with `parking_lot::Mutex` (never held across Python callbacks), `#[pymodule(gil_used = false)]` enabled, and `test_concurrent_access.py` verifies concurrent threads + re-entrancy |
| 0004 | Hand-written stub codegen and no drift gate for generated artifacts | 2026-12-26 (root plan 0027 step 23): `tantra-ffi-codegen` `_tantra.pyi` synced with all native classes/functions/indicators, `test_stub_matches_native.py` enforces parity, CI runs codegen diff + `gen_client_models.py --check` + `mypy --strict` on stubs and generated client models |
|---|-------|-----------|
| 0008 | Arrow decimal rescale truncates; micros timestamps; two store scales | 2026-12-25 (root plan 0027 step 22), `dc52109`: exact scale-8 conversion or an error; `Timestamp(Nanosecond, UTC)` on all exports; store writes `decimal128(38, 8)` and reads 10/8/float64 |
| 0015 | Paper session returned `Decimal('-0')` for a flat position | 2026-12-25 (root plan 0027 step 22), `dc52109`: zero reaches Python as positive zero. The `tantra-examples` `06_paper_trading.py` normalisation can go once examples install this wheel (root plan 0027 step 26) |
| 0007 | Stringly-typed risk refusals and flat exception hierarchy | 2026-12-25 (root plan 0027 step 22), `9758679`: `TantraError` base, `RiskRefused` with `.rule/.code/.context`, `ConversionError` is a `ValueError`; audit record renamed `RiskRefusalRecord` |
| 0011 | Decimal extraction duck-types and accepts floats | 2026-12-25 (root plan 0027 step 22), `9758679`: Rust and Python refuse float, bool, NaN/Inf, scale > 28, magnitude >= 2^96; exponent notation accepted; legacy float boundaries convert explicitly |
| 0016 | No parity vector for core Decimal wire scale; cash-flow optimizer unbound | Closed 2026-12-21 (`c2d2f99`): `test_decimal_wire_parity.py`; `multi_period_cashflow_optimize` bound, stubbed and tested in `test_dossier_and_cashflow.py`. |
| 0009 | `StrategyRunner` "GIL-free batch" was a placeholder checksum; market orders filled at zero — `3b4511b` + `2d5d9b3` (2026-12-03): `run_bars`/`run_ticks` return `RunSummary(processed)`, callbacks resolved once (missing `on_bar` fails fast), per-item `check_signals` + `timeout_s` deadline, `ts_iso` required, market orders need `fill_price`, `tantra.run()` stamps buffered orders with their bar's timestamp/close. Root gap 0012. |
| 0013 | Wheel `Strategy` had no `on_cashflow` hook, deposit schedule, or portfolio baseline — `tantra.funding` (`CashFlow`, `PortfolioBaseline`, `cashflows_from_schedule`), `Strategy.on_cashflow`, `LedgerContext.deposit`/`portfolio_baseline`, `NextOpenExecution.deposit_cash`; runner in tantra-examples `72f5248` | `e609f07` (2026-12-01) |
| 0001 | `tantra` CLI `backtest` is a stub; `serve`/`stub` subcommands are placeholders | Implemented 2026-11-14 (task T9.1): real `backtest` via `tantra.strategy.run`; `serve`/`stub` removed per gap-tracking §4 |
| 0002 | Unused `tantra-market-{finance,feed,store}` workspace deps (declared, nothing consumes them) | Removed 2026-11-13 (root plan 0003 Phase 4 / task T0.5) |
| 0012 | Python wheel lacked `ResearchDossier` / `CashFlowSchedule` / `XIRR` schemas, research-math bindings and `/api/v2/{portfolios,research/dossiers}` client methods | Closed 2026-12-01 (plan 0006): `5e16d0a` (v12 research contracts in `domain_schema.json`/`openapi.json`), `d12e19f` (`Client` portfolio/impact/dossier/cash-flow-backtest methods), `de8911c` (native `tantra.research`: `xirr`, `IndiaFeeSchedule` fees, `calculate_position_size`, options-suitability and concentration gates, dossier/schedule validation); upstream `tantra-risk` `6b0a984` (concentration maps as JSON entry lists). `multi_period_cashflow_optimize` binding blocked on tantra-ledger gap 0026; typed response models on tantra-runtime gap 0023. |
| 0014 | Python `Position` re-implemented ledger math (avg quantize, flat avg reset) instead of binding Rust | Closed 2026-12-05: `d5a9568` (`position_apply_fill` wheel function over `AccountState::apply_position_fill`; golden fill-sequence xfails removed). |

## Related

- [`docs/design/architecture.md`](../design/architecture.md) — crate topology and module map.
