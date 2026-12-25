# Gaps Index — `tantra-ffi`

Per workspace rule `.agents/rules/gap-tracking.md`:
- **Gaps** (`docs/gaps/XXXX-*.md`) are individual missing features, endpoints, or stubs.
- **Plans** (`docs/plans/XXXX-*.md`) are collections of gaps or multi-phase architectural features.
- When a gap is implemented and verified, remove the document from this
  directory and record it in the README "Closed" table below.

## Open Gaps

| # | Title | Scope | Status |
|---|-------|-------|--------|
| [0003](0003-python-risk-never-uses-native-engine.md) | `tantra.risk` never reaches the compiled RiskEngine | high design-flaw | open, narrowed (native facade done `fac0343`; bind remaining risk types) — [plan 0005](../plans/0005-design-review-2026-11.md) |
| [0004](0004-stub-and-codegen-drift-gate.md) | Hand-written stub codegen and no drift gate for generated artifacts | high design-flaw | open, narrowed (native facade done `fac0343`; bind remaining risk types) — [plan 0005](../plans/0005-design-review-2026-11.md) |
| [0005](0005-wheel-release-matrix.md) | Linux-only abi3 wheel, no release pipeline, no version sync | high deployment | open — [plan 0005](../plans/0005-design-review-2026-11.md) |
| [0006](0006-python-fallback-parity-vectors.md) | Pure-Python copies of Rust domain logic without parity vectors | high duplication | open, narrowed (risk parity incl. order-rate/OTR done; freeze case blocked on InstrumentId map-key serde; `fac0343`; other modules remain) — [plan 0005](../plans/0005-design-review-2026-11.md) |
| [0010](0010-pyclass-borrow-under-detach.md) | `#[pyclass]` borrow and re-entrancy under `py.detach` | medium design-flaw | open — [plan 0005](../plans/0005-design-review-2026-11.md) |

## Closed Gaps

| # | Title | Closed In |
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
